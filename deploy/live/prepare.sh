#!/usr/bin/env bash
# Makes deploy/live/config once: settings, secrets, sign-in keys and the
# installation's identity. Everything in it stays out of source control.
set -euo pipefail
cd "$(dirname "$0")/../.."
c=deploy/live/config
if [ -f "$c/app.yaml" ]; then echo "already prepared"; exit 0; fi
docker compose -f docker-compose.live.yaml build backend
mkdir -p "$c"
sed -e 's#^embed_base_url:.*#embed_base_url: http://models:8080/v1#' \
    -e 's#^embed_model:.*#embed_model: small-embed#' \
    -e 's#^embed_dimensions:.*#embed_dimensions: 256#' \
    -e 's#^rerank_enabled:.*#rerank_enabled: true#' \
    -e 's#^rerank_provider:.*#rerank_provider: onprem#' \
    -e 's#^rerank_model:.*#rerank_model: small-rerank#' \
    -e 's#^rerank_base_url:.*#rerank_base_url: http://models:8080/v1#' \
    -e 's#^redis_url:.*#redis_url: redis://redis:6379/0#' \
    -e "s#^public_base_url:.*#public_base_url: \"${PUBLIC_URL:-http://localhost:20801}\"#" \
    config/app.yaml.example > "$c/template.yaml"
printf '\naudit:\n  enabled: true\n  log_dir: /data/audit\n' >> "$c/template.yaml"
sed -e "s#^system_hmac_secret:.*#system_hmac_secret: $(openssl rand -hex 32)#" \
    -e "s#^app_token_secret:.*#app_token_secret: $(openssl rand -hex 32)#" \
    -e 's#^embed_api_key:.*#embed_api_key: "local"#' \
    -e 's#^rerank_api_key:.*#rerank_api_key: "local"#' \
    config/secret.yaml.example > "$c/secret.yaml"
id=$(docker image inspect akb:live --format '{{.Id}}')
run() { docker run --rm -v "$PWD/$c:/installation" akb:live python -m app.cli "$@"; }
run generate-local-session-keyset --output-dir /installation/local-session
run prepare-native-config --source /installation/template.yaml --secret /installation/secret.yaml \
  --output /installation/app.yaml --tenant-id live --namespace akb --image-digest "${id##*@}"
echo prepared
