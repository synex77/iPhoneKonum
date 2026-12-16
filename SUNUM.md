# iPhone Konum: sunum rehberi

## Tek cümlede
iPhone'u USB ile bağla, haritada bir yere tıkla; telefonun GPS konumu oraya ışınlansın ya da çizdiğin rotada yürüsün. Hesap sistemi, ücretsiz ve Pro planları, yönetici paneli var.

## Çalıştırma
`dist\iPhoneKonum\iPhoneKonum.exe` dosyasına çift tıkla. Tüm klasör birlikte taşınmalı (exe tek başına çalışmaz).
Gereken: Windows 10/11, iTunes ya da Apple Devices uygulaması (Apple sürücüleri), iPhone'da Geliştirici Modu.

## Demo akışı (yaklaşık 3 dakika)
1. **Kayıt ol.** İlk açılan hesap otomatik **yönetici** ve **Pro** olur.
2. **Telefonu göster:** listede adı ve iOS sürümü görünür. İlk seferde "Telefonu hazırla".
3. **Işınlan:** arama kutusuna "Eyfel Kulesi" yaz → Işınlan. Telefonda Haritalar'ı kapatıp aç: konum Paris.
4. **Rota:** Rota sekmesi → haritada 3-4 durak → Araba hızı → Rotayı başlat. Telefondaki nokta hareket eder.
5. **Üyelik:** çıkış yap, ikinci bir hesapla kayıt ol (ücretsiz). Rota kilitli, günde 5 ışınlanma sınırı görünür.
6. **Pro kodu:** yönetici hesabıyla gir → ⚙ Yönetici paneli → "+ Yeni kod". Ücretsiz hesapla gir → "Pro kodu gir" → kod → hesap Pro olur.
7. **Gerçek konuma dön** ile bitir.

## Nasıl çalışıyor (teknik slayt)
- **Arayüz:** HTML + Leaflet harita (OpenStreetMap), masaüstü penceresi pywebview (Edge WebView2).
- **Sunucu:** Python yerel HTTP sunucusu, yalnızca 127.0.0.1'den erişilir.
- **Telefonla konuşma:** açık kaynak pymobiledevice3. iOS 17+ için yönetici izni gerektirmeyen tünel kurar ve Apple'ın geliştirici konum simülasyonu servisine (Xcode'un kullandığı) koordinat gönderir.
- **Üyelik:** yerel SQLite (`%APPDATA%\iPhoneKonum\uyeler.db`). Şifreler PBKDF2-SHA256 (200.000 tur, kişiye özel tuz) ile saklanır; oturum çerezi HttpOnly + SameSite=Strict.
- **Planlar:** Ücretsiz = günde 5 ışınlanma; Pro = sınırsız + rota. Pro, yöneticinin ürettiği tek kullanımlık kodla açılır.

## iPhone'da Geliştirici Modu (bir kez)
1. iPhone'u USB ile tak, "Bu Bilgisayara Güven" → şifre.
2. Uygulamada "Telefonu hazırla"ya bas (gizli ayarı görünür yapar).
3. iPhone: Ayarlar → Gizlilik ve Güvenlik → en alttaki Geliştirici Modu → aç → Yeniden Başlat.
4. Açılınca çıkan uyarıda "Aç" → şifre. Uygulamada tekrar "Telefonu hazırla".

## Wi-Fi ile kullanma (kablosuz)
1. Telefon USB'liyken bir kez "📶 Wi-Fi'yi aç"a bas.
2. "Bağlantı" kısmından **🔌 USB** ya da **📶 Wi-Fi**'yi seç (seçim her telefon için hatırlanır). Wi-Fi seçiliyken kabloyu çıkarabilirsin; kablo takılı değilse USB soluk görünür.
3. Telefon ve bilgisayar aynı Wi-Fi ağında olduğu sürece ışınlanma ve rota kablosuz çalışır.
4. Kalıcı mod: bağlantı koparsa uygulama aynı konumu otomatik yeniden gönderir. Uygulama penceresini kapatma (küçültebilirsin); kapatırsan telefon gerçek konumuna döner.

## Bilinen sınırlar
- iOS 17+ için konum, uygulama açık ve kablo takılıyken geçerli; uygulama kapanınca telefon gerçek konumuna döner.
- Haritalar eski konumu önbellekte tutabilir: uygulamayı kapatıp aç.
- Hesaplar bu bilgisayarda tutulur (bulut sunucu yok); ödeme sistemi yerine kodla Pro açılır.
