#!/usr/bin/env bash
# この repo の検査を全部走らせる。手元と CI で同じものを使う。道具の版は uv.lock が決める。
# 1 つ落ちても最後まで走り、落ちた検査の名前を終わりに並べる。
#
# 環境変数 GH_TOKEN が無いと、zizmor は GitHub の API を読む監査 (pin と版の comment の食い違いなど) を飛ばす。
set -uo pipefail
cd "$(dirname "$0")/.." || exit 2

# token は zizmor にだけ渡す。test は product の代わりの見本を動かすので、環境変数から外しておく。
token=${GH_TOKEN:-}
unset GH_TOKEN

run=(uv run --locked --)
failed=()
temp=$(mktemp -d) || exit 2
trap 'rm -rf "$temp"' EXIT

check() {
  local name=$1
  shift
  echo "== $name"
  "$@" || failed+=("$name")
}

audit() {
  ${token:+env "GH_TOKEN=$token"} "${run[@]}" zizmor --min-severity medium --format plain "$@"
}

# template が描いた file も監査する。部品の pin は描いた commit を指し、版の comment が tag にならないので、
# その行だけを local の呼び出しに替える。
audit_rendered() {
  local template name out status=0
  for template in templates/*/; do
    name=$(basename "$template")
    out="$temp/$name"
    "${run[@]}" copier copy --quiet --vcs-ref HEAD --data "template=$name" . "$out" &&
      sed -i.bak 's|kosako/engineering-catalog/\(actions/[a-z-]*\)@.*|./\1|' "$out/.github/workflows/ci.yml" &&
      grep -q 'uses: \./actions/' "$out/.github/workflows/ci.yml" &&
      audit "$out" || status=1
  done
  return "$status"
}

# 監査が効いていることを、わざと壊した見本で見る。14 は、high の所見があるときの終了 code。
audit_rejects_broken_pins() {
  local found status=0 ident
  local wanted=(unpinned-uses)
  if [ -n "${GITHUB_ACTIONS:-}$token" ]; then wanted+=(ref-version-mismatch); fi
  found=$(audit tests/fixtures/zizmor/broken-pins.yml) || status=$?
  if [ "$status" -ne 14 ]; then
    echo "壊した見本で、zizmor の終了 code が 14 でない: $status"
    return 1
  fi
  for ident in "${wanted[@]}"; do
    grep -q "\[$ident\]" <<< "$found" || { echo "壊した見本を、監査 $ident が落とさなかった"; return 1; }
  done
}

check "文書" "${run[@]}" python -I -B scripts/check_docs.py
check "JSON" "${run[@]}" python -I -B scripts/self_check.py
check "要求の文書" "${run[@]}" python -I -B scripts/check_requirements.py
check "test" "${run[@]}" python -I -B -m unittest discover -s scripts/tests
check "test (点検 ci-evidence)" "${run[@]}" python -I -B -m unittest discover -s checks/ci-evidence/tests
check "lint" "${run[@]}" ruff check .
check "整形" "${run[@]}" ruff format --check .
check "型" "${run[@]}" mypy
check "監査" audit .
check "監査 (template が描いた file)" audit_rendered
check "監査 (壊した見本)" audit_rejects_broken_pins

if [ "${#failed[@]}" -gt 0 ]; then
  echo "落ちた検査:"
  printf -- '- %s\n' "${failed[@]}"
  exit 1
fi
echo "全部通った"
