#include <windows.h>
#include <winrt/Windows.Foundation.h>
#include <winrt/Windows.Foundation.Collections.h>
#include <winrt/Windows.Globalization.h>
#include <winrt/Windows.Media.Ocr.h>
#include <winrt/Windows.Graphics.Imaging.h>
#include <winrt/Windows.Storage.Streams.h>
#include <sstream>
using namespace winrt;
using namespace Windows::Graphics::Imaging;
using namespace Windows::Media::Ocr;
using namespace Windows::Storage::Streams;
extern "C" __declspec(dllexport) int words(unsigned char* pixels, int w, int h, wchar_t* result,int capacity) {
    auto hr=CoInitializeEx(nullptr, COINIT_MULTITHREADED);
    if(FAILED(hr)) return -1;
    struct Cleanup { ~Cleanup(){CoUninitialize();} } cleanup;
    try {
        auto engine=OcrEngine::TryCreateFromLanguage(Windows::Globalization::Language(L"tr-TR"));
        if(!engine) engine=OcrEngine::TryCreateFromUserProfileLanguages();
        if(!engine) return -2;
        DataWriter writer;
        writer.WriteBytes({pixels, pixels+w*h});
        auto bitmap=SoftwareBitmap::CreateCopyFromBuffer(writer.DetachBuffer(),BitmapPixelFormat::Gray8,w,h);
        auto recognition=engine.RecognizeAsync(bitmap).get();
        std::wostringstream output;
        for(auto line:recognition.Lines()) for(auto word:line.Words()){
            auto b=word.BoundingRect();
            output<<int(b.X+b.Width/2)<<L" "<<int(b.Y+b.Height/2)<<L" "<<word.Text().c_str()<<L"\n";
        }
        auto value=output.str();
        if(value.size()>=capacity) return -3;
        wcscpy_s(result,capacity,value.c_str());
        return 0;
    } catch(...) { return -4; }
}

