#!/bin/sh
# API'yi bu bilgisayarda (docker compose) başlatır; cihaz kimliği verilirse uygulamayı kabloyla bağlı telefona kurar.
#   sh mobile/telefona_kur.sh            sunucuyu hazırlar, adresini yazar, bağlı cihazları listeler
#   sh mobile/telefona_kur.sh <cihaz-id> ayrıca kurar (Android ya da iPhone)
# Telefon ve bilgisayar aynı Wi-Fi'da olmalı. Kurum ağları cihazları birbirinden yalıtabilir; o zaman
# telefonun kişisel erişim noktasına bağlanın. IP değişirse betiği parametresiz çalıştırıp yeni adresi
# uygulamanın giriş ekranındaki "Sunucu" düğmesinden girin.
set -e
cd "$(dirname "$0")/.."
IP=$(ipconfig getifaddr en0 || ipconfig getifaddr en1)
# Fotoğraf bağlantıları telefondan açılabilsin diye depo adresi bilgisayarın IP'si olmalı.
if ! grep -q "^S3_PUBLIC_ENDPOINT=$IP:9000$" .env; then
  sed -i '' "s/^S3_PUBLIC_ENDPOINT=.*/S3_PUBLIC_ENDPOINT=$IP:9000/" .env
  echo ".env: S3_PUBLIC_ENDPOINT=$IP:9000"
fi
docker compose up -d api worker
for _ in $(seq 30); do curl -sf "http://$IP:8080/docs" >/dev/null && break; sleep 1; done  # API'nin açılmasını bekle
curl -sf "http://$IP:8080/docs" >/dev/null || { echo "API http://$IP:8080 adresinde yanıt vermiyor."; exit 1; }
echo "Sunucu adresi: $IP  (uygulamada giriş ekranı > Sunucu)"
if [ -z "$1" ]; then
  flutter devices
  echo "Kurmak için: sh mobile/telefona_kur.sh <cihaz-id>"
  exit 0
fi
cd mobile
flutter run --release -d "$1" --dart-define=API_URL="http://$IP:8080"
