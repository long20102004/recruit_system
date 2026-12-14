# Dung chung cho setup.sh va ft-compare.sh (source, khong chay truc tiep). Can ham rssh cua script goi.
# May GPU tu tai GGUF tu kho private tren Hugging Face, nhanh hon nhieu so voi day tu may local.
# Token chi doc: bien HF_READ_TOKEN hoac file ~/.config/hirelens/hf-read.env (HF_READ_TOKEN=...).
# Token di qua stdin cua SSH, khong ghi len dia hay tham so lenh tren may GPU.
HF_MODEL_REPO=${HF_MODEL_REPO:-hocnguyen1102/hirelens-cv-extraction}

# SHA256 da ghim theo ten file; in rong neu khong biet.
hf_model_sha() {
  case $1 in
    model-finetune-q4_k_m.gguf) echo ab3cea6aaabdcf78cd2f9d3dec02f394de31881a88d872c073360a3ae825afb2 ;;
    model-v4-q4_k_m.gguf) echo 03c6b0c3294ec1d32b00ef9ed975df2741763550cbba915c0f8f7db15aa6ed7c ;;
    model-base-q4_k_m.gguf) echo 9819664322b0979f9fbea3a70873cf4ae09769c2b483280c772b5a7b275b5234 ;;
    model-v7aug-q4_k_m.gguf) echo b729b58dab7810a15bc3a15fcc8f83077f4d3c0722b5bbee9ef1d8ba1ad91627 ;;
    model-v7aug2-q4_k_m.gguf) echo 3b1de06e868fd8a22f54d99ac6b70c46ef0a9f29341a07407ecf9c5233b19ca3 ;;
    model-v8-q4_k_m.gguf) echo ab3cea6aaabdcf78cd2f9d3dec02f394de31881a88d872c073360a3ae825afb2 ;;
    model-v9-q4_k_m.gguf) echo c6d411119f061e6878c9b380f0d0e8d1c6b4a543fe91af28056886f2a494b980 ;;
  esac
}

# remote_model_ok <thu muc tren may GPU> <ten file> <sha256>
remote_model_ok() {
  rssh "cd '$1' 2>/dev/null && echo '$3  $2' | sha256sum -c --status 2>/dev/null" </dev/null
}

# hf_pull_model <thu muc tren may GPU> <ten file> <sha256>
# Tra ve 0 neu file tren may GPU da dung SHA256 (co san hoac vua tai), khac 0 de script goi dung cach du phong.
hf_pull_model() {
  local dir=$1 name=$2 sha=$3 token=${HF_READ_TOKEN:-} cfg="$HOME/.config/hirelens/hf-read.env"
  [[ -n $sha ]] || { echo "Khong biet SHA256 cua $name, khong tai tu Hugging Face."; return 1; }
  remote_model_ok "$dir" "$name" "$sha" && { echo "$name da co tren may GPU, dung SHA256."; return 0; }
  if [[ -z $token && -r $cfg ]]; then token=$(sed -n 's/^HF_READ_TOKEN=//p' "$cfg" | tail -1); fi
  [[ -n $token ]] || { echo "Khong co HF_READ_TOKEN, khong tai tu Hugging Face."; return 1; }
  echo "May GPU tai $name tu Hugging Face ($HF_MODEL_REPO)..."
  printf 'Authorization: Bearer %s\n' "$token" | rssh "mkdir -p '$dir' && cd '$dir' &&
    curl -fL --retry 3 -sS -H @- -o '$name.part' 'https://huggingface.co/$HF_MODEL_REPO/resolve/main/$name' &&
    echo '$sha  $name.part' | sha256sum -c --status && chmod 644 '$name.part' && mv -f '$name.part' '$name' ||
    { rm -f '$name.part'; exit 1; }" || { echo "Tai $name tu Hugging Face loi hoac sai SHA256."; return 1; }
}
