#!/bin/sh
# Testleri çalıştırır ve değerlendirme grafiklerini üretir. Kullanım (dogruev/ içinden):
#   sh eval/calistir.sh ../Gorseller
set -e
CIKTI=$(cd "${1:-../Gorseller}" 2>/dev/null && pwd || (mkdir -p "${1:-../Gorseller}" && cd "${1:-../Gorseller}" && pwd))
docker compose up -d db redis minio
docker compose run --rm -v "$PWD/backend:/srv/backend" -v "$PWD/ml:/srv/ml" -v "$PWD/eval:/srv/eval" \
  -v "$CIKTI:/out" -e PYTHONDONTWRITEBYTECODE=1 -e MPLCONFIGDIR=/tmp/mpl api sh -c \
  'pip install -q --user matplotlib && pytest -q -p no:cacheprovider --junitxml=/tmp/pytest.xml; python /srv/eval/grafikler.py /out /tmp/pytest.xml'
