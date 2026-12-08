"""Exercise remote fetch with synthetic files and local SSH/rsync stubs only."""

import hashlib
import os
from pathlib import Path
import shutil
import subprocess

import pytest


REPO = Path(__file__).resolve().parents[4]


@pytest.mark.parametrize("case", ["ok", "sibling", "missing", "mismatch", "ssh_error"])
def test_train_fetch_requires_gpu_gguf_checksum_before_cleanup(tmp_path, case):
    repo = tmp_path / "repo"
    scripts = repo / "infra/gpu-remote"
    scripts.mkdir(parents=True)
    script = scripts / "train-v7.sh"
    shutil.copy(REPO / "infra/gpu-remote/train-v7.sh", script)
    home = tmp_path / "gpu"
    remote = home / "hirelens-train-v7"
    name = "v7_full_train_aug2"
    run = remote / "runs" / name
    run.mkdir(parents=True)
    (remote / "job.runs").write_text("full:train_aug2\n")
    (remote / "job.smoke").write_text("0\n")
    (run / "DONE").touch()
    data = remote / "data/retrain_v7"
    data.mkdir(parents=True)
    (data / "synthetic.jsonl").write_text("{}\n")
    if case != "missing":
        gguf = run / ("gguf_gguf" if case == "sibling" else "gguf")
        gguf.mkdir()
        (gguf / "model.gguf").write_bytes(b"synthetic GGUF")
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    ssh = bin_dir / "ssh"
    ssh.write_text("""#!/usr/bin/env python3
import os, subprocess, sys
command = sys.argv[-1]
if command == 'printf %s "$HOME"':
    print(os.environ["FAKE_GPU_HOME"], end="")
    sys.exit(0)
if os.environ["FETCH_CASE"] == "ssh_error" and "bash -s" in command:
    sys.exit(255)
sys.exit(subprocess.run(["bash", "-c", command]).returncode)
""")
    rsync = bin_dir / "rsync"
    rsync.write_text("""#!/usr/bin/env python3
from pathlib import Path
import os, shutil, sys
source, destination = sys.argv[-2:]
source = Path(source.split(":", 1)[1])
destination = Path(destination)
shutil.copytree(source, destination, dirs_exist_ok=True)
if os.environ["FETCH_CASE"] == "mismatch":
    for path in destination.rglob("*.gguf"):
        path.write_bytes(b"damaged synthetic GGUF")
""")
    ssh.chmod(0o755)
    rsync.chmod(0o755)
    env = {**os.environ, "PATH": f"{bin_dir}:{os.environ['PATH']}",
           "FAKE_GPU_HOME": str(home), "FETCH_CASE": case}
    result = subprocess.run(["bash", str(script), "fake-host", "22", "--fetch-only"],
                            env=env, text=True, capture_output=True, timeout=15)
    if case in ("ok", "sibling"):
        assert result.returncode == 0, result.stdout + result.stderr
        assert not data.exists()
        assert not run.exists()
        dest = repo / "ai-service/extraction/data/retrain_v7_runs" / name
        manifest = (dest / "GPU_SHA256SUMS").read_text()
        assert hashlib.sha256(b"synthetic GGUF").hexdigest() in manifest
        assert len(list(dest.rglob("*.gguf"))) == 1
    else:
        assert result.returncode != 0
        assert data.exists() and run.exists()
        assert "GGUF" in result.stdout + result.stderr


@pytest.mark.parametrize("name", ["train-v7.sh", "ft-compare.sh"])
def test_remote_script_syntax(name):
    subprocess.run(["bash", "-n", str(REPO / "infra/gpu-remote" / name)], check=True)


@pytest.mark.parametrize("mode", ["venv", "docker"])
def test_compare_passes_budget_models_and_checks_uploaded_gguf(tmp_path, mode):
    repo = tmp_path / "repo"
    scripts = repo / "infra/gpu-remote"
    scripts.mkdir(parents=True)
    script = scripts / "ft-compare.sh"
    shutil.copy(REPO / "infra/gpu-remote/ft-compare.sh", script)
    (scripts / "hf-model.sh").write_text("""
hf_pull_model() { return 0; }
remote_model_ok() { printf 'CHECKSUM %s %s %s\\n' "$1" "$2" "$3" >> "$COMMAND_LOG"; }
""")
    ext = repo / "ai-service/extraction"
    (ext / ".venv/bin").mkdir(parents=True)
    py = ext / ".venv/bin/python"
    py.write_text('#!/usr/bin/env bash\nprintf "PY %s\\n" "$*" >> "$COMMAND_LOG"\n')
    py.chmod(0o755)
    models = tmp_path / "models"
    models.mkdir()
    for name in ("v7aug", "v7aug2"):
        (models / f"{name}.gguf").write_bytes(name.encode())
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    ssh = bin_dir / "ssh"
    ssh.write_text("""#!/usr/bin/env python3
import os, sys
command = sys.argv[-1]
with open(os.environ["COMMAND_LOG"], "a") as stream:
    stream.write("SSH " + command + "\\n")
if "echo base=" in command:
    print("base=1 v7aug=1 v7aug2=1 DONE")
""")
    rsync = bin_dir / "rsync"
    rsync.write_text('#!/usr/bin/env bash\nprintf "RSYNC %s\\n" "$*" >> "$COMMAND_LOG"\n')
    sleep = bin_dir / "sleep"
    sleep.write_text("#!/usr/bin/env bash\nexit 0\n")
    for path in (ssh, rsync, sleep):
        path.chmod(0o755)
    log = tmp_path / "commands"
    env = {**os.environ, "PATH": f"{bin_dir}:{os.environ['PATH']}",
           "COMMAND_LOG": str(log), "MAX_NEW_TOKENS": "5000"}
    result = subprocess.run(
        ["bash", str(script), "fake-host", "22", "--mode", mode, "--keep", "--n-ctx", "16384",
         "--v7aug-gguf", str(models / "v7aug.gguf"),
         "--v7aug2-gguf", str(models / "v7aug2.gguf")],
        env=env, text=True, capture_output=True, timeout=15,
    )
    assert result.returncode == 0, result.stdout + result.stderr
    commands = log.read_text()
    assert "MAX_NEW_TOKENS=5000" in commands
    assert "--n-ctx 16384" in commands
    for name in ("base", "v7aug", "v7aug2"):
        assert f"--out run/{name}" in commands
    for name in ("v7aug", "v7aug2"):
        sha = hashlib.sha256(name.encode()).hexdigest()
        assert f"CHECKSUM /root/hirelens-ft-compare/merged_model model-{name}-q4_k_m.gguf {sha}" in commands
    assert '--prompt-version v7' in commands
    assert 'c.MODELS = ("base", "v7aug", "v7aug2")' in commands
