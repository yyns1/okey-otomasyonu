@echo off
if not exist build mkdir build
call "%ProgramFiles%\Microsoft Visual Studio\2022\Community\VC\Auxiliary\Build\vcvars64.bat"
cl /utf-8 /nologo /O2 /EHsc /MT /LD strategy.cpp /Fobuild\strategy.obj /Festrategy.dll /link /IMPLIB:build\strategy.lib
cl /utf-8 /nologo /std:c++17 /O2 /EHsc /MT /LD ocr.cpp /Fobuild\ocr.obj /Feocr.dll /link WindowsApp.lib ole32.lib /IMPLIB:build\ocr.lib
