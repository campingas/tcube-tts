set dotenv-load := true

repo := justfile_directory()
voxtral_python := repo + "/.venv-voxtral-mlx/bin/python"
vietnamese_python := repo + "/.venv-vietnamese-vits/bin/python"
voxtral_public_url := "https://127.0.0.1:11445"
vietnamese_public_url := "https://127.0.0.1:11446"

default:
    just --list

install:
    just install-voxtral
    just install-vietnamese

install-voxtral:
    uv venv --python 3.12 "{{repo}}/.venv-voxtral-mlx"
    uv pip install --python "{{voxtral_python}}" -r "{{repo}}/voxtral/requirements.txt"

install-vietnamese:
    uv venv --python 3.12 "{{repo}}/.venv-vietnamese-vits"
    uv pip install --python "{{vietnamese_python}}" -r "{{repo}}/vietnamese-vits/requirements.txt"

run-voxtral:
    HF_HOME="{{repo}}/voxtral/.hf-cache" VOXTRAL_OUTPUT_DIR="{{repo}}/voxtral/outputs" VOXTRAL_MLX_PORT=10110 "{{voxtral_python}}" "{{repo}}/voxtral/server.py"

run-voxtral-ui:
    HF_HOME="{{repo}}/voxtral/.hf-cache" VOXTRAL_OUTPUT_DIR="{{repo}}/voxtral/outputs" "{{voxtral_python}}" "{{repo}}/voxtral/ui.py"

run-vietnamese:
    HF_HOME="{{repo}}/vietnamese-vits/.hf-cache" MPLCONFIGDIR="{{repo}}/vietnamese-vits/.matplotlib-cache" VIETNAMESE_VITS_OUTPUT_DIR="{{repo}}/vietnamese-vits/outputs" VIETNAMESE_VITS_API_PORT=10111 "{{vietnamese_python}}" "{{repo}}/vietnamese-vits/server.py"

run-vietnamese-ui:
    HF_HOME="{{repo}}/vietnamese-vits/.hf-cache" MPLCONFIGDIR="{{repo}}/vietnamese-vits/.matplotlib-cache" VIETNAMESE_VITS_OUTPUT_DIR="{{repo}}/vietnamese-vits/outputs" "{{vietnamese_python}}" "{{repo}}/vietnamese-vits/ui.py"

caddy-validate:
    caddy validate --config "{{repo}}/Caddyfile" --adapter caddyfile

run-caddy:
    caddy run --config "{{repo}}/Caddyfile" --adapter caddyfile

check:
    uvx ruff check voxtral vietnamese-vits
    "{{voxtral_python}}" -m py_compile "{{repo}}/voxtral/server.py" "{{repo}}/voxtral/ui.py"
    "{{vietnamese_python}}" -m py_compile "{{repo}}/vietnamese-vits/server.py" "{{repo}}/vietnamese-vits/ui.py"

health:
    if [ -n "${TCUBE_SPEECH_API_CA_CERT:-}" ]; then curl -fsS --cacert "$TCUBE_SPEECH_API_CA_CERT" "{{voxtral_public_url}}/health"; else curl -fsS -k "{{voxtral_public_url}}/health"; fi
    if [ -n "${TCUBE_SPEECH_API_CA_CERT:-}" ]; then curl -fsS --cacert "$TCUBE_SPEECH_API_CA_CERT" "{{voxtral_public_url}}/v1/audio/voices"; else curl -fsS -k "{{voxtral_public_url}}/v1/audio/voices"; fi
    if [ -n "${TCUBE_SPEECH_API_CA_CERT:-}" ]; then curl -fsS --cacert "$TCUBE_SPEECH_API_CA_CERT" "{{vietnamese_public_url}}/health"; else curl -fsS -k "{{vietnamese_public_url}}/health"; fi

sample-voxtral output='/tmp/tcube-voxtral.wav':
    if [ -n "${TCUBE_SPEECH_API_CA_CERT:-}" ]; then curl -fsS --cacert "$TCUBE_SPEECH_API_CA_CERT" "{{voxtral_public_url}}/v1/audio/speech" -H 'content-type: application/json' -d '{"input":"Can you clap?","voice":"cheerful_female","response_format":"wav"}' -o "{{output}}"; else curl -fsS -k "{{voxtral_public_url}}/v1/audio/speech" -H 'content-type: application/json' -d '{"input":"Can you clap?","voice":"cheerful_female","response_format":"wav"}' -o "{{output}}"; fi

sample-vietnamese output='/tmp/tcube-vietnamese.wav':
    if [ -n "${TCUBE_SPEECH_API_CA_CERT:-}" ]; then curl -fsS --cacert "$TCUBE_SPEECH_API_CA_CERT" "{{vietnamese_public_url}}/v1/audio/speech" -H 'content-type: application/json' -d '{"input":"Con vỗ tay nào, giỏi lắm!","response_format":"wav"}' -o "{{output}}"; else curl -fsS -k "{{vietnamese_public_url}}/v1/audio/speech" -H 'content-type: application/json' -d '{"input":"Con vỗ tay nào, giỏi lắm!","response_format":"wav"}' -o "{{output}}"; fi
