# Yerel Altyazı · 0.1

Windows için Türkçe ses ve videoyu bilgisayarda yazıya çeviren küçük bir araç.
Düz metin (`.txt`) ve zaman kodlu altyazı (`.srt`) üretir. JARVIS, Docker,
ek bir abonelik veya API anahtarı gerektirmez.

## Windows'ta çalıştırma

1. ZIP dosyasını bir klasöre **tamamen çıkarın**.
2. [Python 3.12 (64 bit)](https://www.python.org/downloads/windows/) kurulu değilse
   kurun. Kurulumda `Add python.exe to PATH` ve `tcl/tk and IDLE` açık olsun.
   Python 3.11 de kullanılabilir.
3. `Baslat.cmd` dosyasına çift tıklayın. İlk çalıştırmada Python paketleri kurulur.
4. Bir ses veya video dosyası ve çıktı klasörü seçip dönüştürmeyi başlatın.
   İlk dönüştürmede Whisper'ın çok dilli modeli indirilir. Sonraki çalıştırmalarda
   yereldeki model kullanılır. İndirme tamamlandıktan sonra arayüzde
   **Çevrimdışı** seçeneğini açabilir veya interneti kapatabilirsiniz.

.NET, özel sürücü, yönetici izni ve harici bir FFmpeg kurulumu gerekmez.
Araç CPU kullanır; uzun kayıtlarda bekleme süresi uzayabilir.

## Gizlilik ve doğruluk

Ses ve video seçtiğiniz bilgisayarda okunur; uygulama medya dosyanızı internete
göndermez. İlk kurulumda paketler ve model için internet gerekir. Önce halka açık
olmayan kısa bir deneme kaydıyla test edin. Gürültü, üst üste konuşma ve özel adlar
hatalı yazılabilir. Sonucu paylaşmadan önce kontrol edin. İlk sürüm konuşmacıları
ayırt etmez ve altyazı satırlarının zamanları otomatik tahmindir.

## Komut satırı

Paket kurulduktan sonra Windows PowerShell'de, projenin klasöründen:

```powershell
& .\.venv\Scripts\python.exe app.py "C:\Kayitlar\ornek.mp4" --output-dir "C:\Kayitlar\Altyazi" --model base
```

Parametresiz `app.py` masaüstü penceresini açar. Komut seçenekleri için
`app.py --help` çalıştırın.

## Altyapı

Türkçe konuşma tanıma için [faster-whisper](https://github.com/SYSTRAN/faster-whisper)
ve çok dilli Whisper modeli kullanılır. Bağımlılıklar ve model bu dağıtıma
kopyalanmaz; kendi lisanslarıyla ayrı olarak indirilir.
