# iPhone Konum

iPhone'un GPS konumunu bilgisayardan değiştiren masaüstü uygulaması. Haritada bir yere tıkla, telefon oraya ışınlansın ya da çizdiğin rotada yürüsün. USB veya Wi-Fi ile çalışır; jailbreak gerekmez.

*A desktop app (Windows & Linux) that sets an iPhone's GPS location from a map, over USB or Wi-Fi, using Apple's developer location simulation via [pymobiledevice3](https://github.com/doronz88/pymobiledevice3).*

## Özellikler
- **Işınlan:** haritaya tıkla ya da adres ara, tek tuşla konumu değiştir.
- **Rota:** durakları çiz, yürüme / bisiklet / araba hızında hareket et.
- **Çoklu telefon:** birden fazla iPhone'u aynı anda ya da ayrı ayrı ışınla.
- **Kalıcı mod:** bağlantı koparsa aynı konum otomatik yeniden gönderilir; oturum 10 sn'de bir canlı tutulur.
- **USB ve Wi-Fi:** bir kez USB ile eşleştir, sonra kablosuz kullan.
- **Arka planda çalışma:** konum açıkken pencereyi kapatınca uygulama gizlenir, konum korunur.
- **Hesaplar:** yerel kullanıcı sistemi (ücretsiz / Pro, yönetici paneli). Her şey bilgisayarda kalır, bulut yok.

## Gereksinimler
- iOS 17 veya üstü (eski sürümler de büyük ölçüde çalışır) ve iPhone'da **Geliştirici Modu**.
- Python 3.11+.
- **Windows:** iTunes veya Apple Devices uygulaması (Apple sürücüleri için).
- **Linux:** USB için `usbmuxd` (`sudo pacman -S usbmuxd` / `sudo apt install usbmuxd`, sonra `sudo systemctl enable --now usbmuxd`).

## Kurulum
```bash
git clone https://github.com/synex77/iPhoneKonum.git
cd iPhoneKonum
python -m venv .venv
```
Windows:
```bat
.venv\Scripts\pip install -r requirements.txt
baslat.bat
```
Linux:
```bash
.venv/bin/pip install -r requirements.txt
./baslat.sh
```
Pencere açılmazsa `python app.py --browser` ile tarayıcıda açılır.

## Kullanım
1. Kayıt ol (ilk hesap otomatik yönetici olur).
2. iPhone'u USB ile tak, "Bu Bilgisayara Güven" de. Uygulamada **Telefonu hazırla**'ya bas.
3. iPhone'da: Ayarlar → Gizlilik ve Güvenlik → Geliştirici Modu → aç → yeniden başlat.
4. Haritada bir yer seç → **Işınlan**. Birden çok telefon bağlıysa **Tüm telefonlara uygula** kutusunu işaretleyebilirsin.
5. Bitirince **Gerçek konuma dön**.

Kablosuz kullanım için USB takılıyken bir kez **Wi-Fi'yi aç**'a bas; sonra telefon ve bilgisayar aynı ağdayken 📶 Wi-Fi'yi seç. Telefon kilitli uzun süre beklerse Wi-Fi bağlantısı uykuya geçebilir; uzun kullanımda USB ya da "Otomatik Kilit: Asla" önerilir.

## Windows kurulum dosyası üretmek
```bat
build.bat     :: PyInstaller ile release\iPhoneKonum\ klasörü
kurulum.bat   :: Inno Setup 6 ile installer\iPhoneKonum-Kurulum.exe
```

## Testler
```bash
python test_keepalive.py
python test_coklu.py
```

## Nasıl çalışır
- **Arayüz:** HTML + [Leaflet](https://leafletjs.com) (OpenStreetMap), masaüstü penceresi [pywebview](https://pywebview.flowrl.com).
- **Sunucu:** yalnızca `127.0.0.1`'de dinleyen yerel Python HTTP sunucusu.
- **Telefon:** pymobiledevice3 ile iOS 17+ tüneli kurulur ve Xcode'un kullandığı geliştirici konum simülasyonu servisine koordinat gönderilir.
- **Veri:** kullanıcılar yerel SQLite'ta (Windows `%APPDATA%\iPhoneKonum`, Linux `~/.local/share/iPhoneKonum`). Şifreler PBKDF2-SHA256 ile saklanır.

## Sorumlu kullanım
Bu araç geliştirme, test ve kişisel kullanım içindir. Konumu yalnızca kendi cihazlarında ya da sahibinin izniyle değiştir. Oyunların ve uygulamaların kullanım koşulları sahte konumu yasaklayabilir; sorumluluk kullanıcıdadır.

## Lisans
[MIT](LICENSE)
