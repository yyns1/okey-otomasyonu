# Okey Otomasyonu

Windows üzerinde kartları ekrandan tanıyan, olası üçlüleri puanlayan ve hamle seçen bir Okey uygulaması. Strateji motoru masaüstünden bağımsız olarak da denenebilir.

## İlk deneme · çevrimdışı simülasyon

64 bit Windows, Python 3.11 veya üzeri, Visual Studio 2022 Community için C++ masaüstü araçları ve Windows SDK gerekir. PowerShell'de proje dizininden çalıştırın.

```powershell
python -m pip install -r requirements.txt
.\compile.cmd
python simulate.py 10
python -m unittest -b
```

Derleme betiği standart Community kurulum dizinini kullanır. Başka bir sürüm varsa `vcvars64.bat` yolunu yerel kurulumunuza uyarlayın. Simülasyon aynı dağıtımları iki stratejiyle oynar. Çıktı sırasıyla stratejiyi, dağıtım sayısını, ortalama puanı, en az 300 ve en az 400 puan alınan tur sayılarını gösterir. Yerel ekran örnekleri bulunmayan testler atlanır.

## Modüller

- [game.py](game.py) ve [strategy.cpp](strategy.cpp) geçerli hamleleri değerlendirir.
- [auto.py](auto.py) ve [entry.py](entry.py) kartları, paneli ve onay alanlarını tanır.
- [launcher.py](launcher.py) görüntü dosyasıyla deneme ve ekran kontrolü sunar.
- [progress.py](progress.py) tamamlanmayan turların durumunu yerel olarak saklar.

## Masaüstü arayüzü

`python launcher.py` ile açın. Önce **Görüntü dosyası dene** seçeneğini kullanın. Ekran kontrolü için F8, durdurmak için F9 kullanılır. Otomatik tur modu, ön plandaki pencerenin tam başlığı ile `OKEY_WINDOW_TITLE` ortam değişkeni eşleşmedikçe başlamaz.

Bu sürüm belirli bir kart panelinin görsel düzenine bağlıdır. Otomatik mod fare ve klavye girdisi gönderir, setleri ve oyun içi bakiyeyi harcayabilir. Yalnızca izin verilen test ortamlarında kullanın. Çalıştırılabilir dosyalar, günlükler, kullanıcı ayarları ve tam ekran kayıtları dağıtıma dahil değildir.
