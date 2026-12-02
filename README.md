# MZK Downloader

Python (`PySide6` ve `yt-dlp`) tabanlı, koyu temalı, tekli video ve oynatma listesi (playlist) destekli masaüstü MP3 / MP4 indirme uygulaması.

## Özellikler

- **MP3 ve MP4 İndirme:** En iyi ses (192 kbps MP3) veya video+ses birleştirme (MP4) desteği.
- **Oynatma Listesi Desteği:** Playlist bağlantılarında yalnızca ilgili videoyu ya da tüm listeyi indirme seçimi.
- **Anlık İptal:** İndirme veya FFmpeg dönüştürme aşamasında işlemi anında durdurma ve geçici dosyaları temizleme.
- **Klasör Yönetimi:** İndirilen dosyaları otomatik olarak `MP3_Muzikler` ve `MP4_Videolar` klasörlerine ayırır.

## Kurulum ve Çalıştırma (Kaynak Koddan)

1. Depoyu klonlayın ve proje klasörüne girin:
   ```bash
   git clone [https://github.com/mahmutzahit/MZKDownloader.git](https://github.com/KULLANICI_ADIN/MZKDownloader.git)
   cd MZKDownloader
   ```

2. Sanal ortam oluşturup etkinleştirin:
   ```bash
   python -m venv .venv
   .venv\Scripts\activate
   ```

3. Gerekli kütüphaneleri yükleyin:
   ```bash
   pip install -r requirements.txt
   ```

4. **FFmpeg Kurulumu:** `ffmpeg.exe` dosyasını indirip proje içindeki `Tools/ffmpeg.exe` konumuna yerleştirin.

5. Uygulamayı başlatın:
   ```bash
   python main.py
   ```

## Windows `.exe` Paketi Oluşturma

Proje kök dizinindeki `exe_olustur.bat` dosyasını çalıştırarak `dist\MZK Downloader\` altında taşınabilir Windows uygulamasını oluşturabilirsiniz.

## Sorumluluk Reddi

Bu yazılım yalnızca kişisel kullanım ve telif hakkı bulunmayan veya indirme iznine sahip olduğunuz içerikler içindir.