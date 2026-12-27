#!/usr/bin/env bash
# Tắt và xoá môi trường test (chỉ project hltest, dữ liệu thử).
"${WORK:-$HOME/.cache/hirelens-test}/dc.sh" down -v; docker rmi hltest-cvmatch hltest-interview 2>/dev/null
