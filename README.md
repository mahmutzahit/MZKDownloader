# MZK Downloader

**MZK Downloader**, `Python`, `PySide6` ve `yt-dlp` altyapısıyla geliştirilmiş; sade ve modern koyu arayüze sahip, tekli video ve oynatma listesi (playlist) destekli masaüstü MP3 / MP4 indirme uygulamasıdır.

![MZK Downloader Arayüzü](screenshot.png)

## Öne Çıkan Özellikler

* **Yüksek Kaliteli MP3 ve MP4 İndirme:** En iyi ses akışını `192 kbps MP3` formatına dönüştürür veya en yüksek uyumlu video ve ses akışlarını birleştirerek `MP4` çıktısı üretir.
* **Akıllı Oynatma Listesi (Playlist) Yönetimi:** Playlist bağlantılarında kullanıcıya yalnızca açılan videoyu mu yoksa tüm listeyi mi indirmek istediğini sorar.
* **Anlık İşlem İptali ve Temizlik:** İndirme veya `FFmpeg` birleştirme/dönüştürme aşamasında işlemi milisaniyeler içinde durdurur; yarım kalan geçici dosyaları ve önbellek klasörlerini otomatik temizler.
* **Kilitlenmeye Dayanıklı Geçici Dizin Mimarisi:** İndirme işlemleri sistemin yerel geçici dizininde (`%TEMP%`) yürütülüp tamamlandığında hedef klasöre taşınır; bulut senkronizasyon (OneDrive vb.) kaynaklı dosya kilidi hatalarını önler.
* **Otomatik Klasörleme:** Tamamlanan dosyaları uygulama dizininde `MP3_Muzikler` ve `MP4_Videolar` klasörlerine ayırır; tek tıkla klasörü açma imkânı sunar.
* **Tek Tıkla Bakım ve Derleme Scriptleri:** `ytdlp_guncelle.bat` ile `yt-dlp` motorunu güncel tutabilir, `exe_olustur.bat` ile taşınabilir Windows `.exe` paketi üretebilirsiniz.

## Kurulum ve Çalıştırma (Kaynak Koddan)

1. Depoyu bilgisayarınıza klonlayın ve proje dizinine girin:
   ```bash
   git clone [https://github.com/mahmutzahit/MZKDownloader.git](https://github.com/mahmutzahit/MZKDownloader.git)
   cd MZKDownloader
   ```

2. Sanal ortam oluşturup etkinleştirin:
   ```bash
   python -m venv .venv
   .venv\Scripts\activate
   ```

3. Gerekli Python kütüphanelerini yükleyin:
   ```bash
   pip install -r requirements.txt
   ```

4. **FFmpeg Kurulumu:** `ffmpeg.exe` dosyasını indirip proje klasörü içindeki `Tools/ffmpeg.exe` konumuna yerleştirin.

5. Uygulamayı başlatın:
   ```bash
   python main.py
   ```

## Windows `.exe` Paketi Oluşturma ve Güncelleme

* **Motor Güncelleme:** `ytdlp_guncelle.bat` dosyasına çift tıklayarak sanal ortamdaki `yt-dlp` sürümünü güncelleyebilirsiniz.
* **Taşınabilir `.exe` Derleme:** `exe_olustur.bat` dosyasını çalıştırarak `dist\MZK Downloader\` altında Python gerektirmeyen masaüstü uygulamasını oluşturabilirsiniz. *(Not: Uygulama `--onedir` modunda derlendiği için `MZK Downloader.exe` dosyası yanındaki `_internal` klasörüyle birlikte taşınmalıdır.)*

## Lisans

Bu proje [MIT Lisansı](LICENSE) altında açık kaynak olarak sunulmaktadır.

## Sorumluluk Reddi

Bu yazılım yalnızca kişisel kullanım ve telif hakkı bulunmayan veya indirme iznine sahip olduğunuz içerikler içindir.