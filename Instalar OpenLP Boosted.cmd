@echo off
setlocal
pushd "%~dp0" || exit /b 1
set "EXE=OpenLP-Boosted-v4.0.0-boosted.2-Windows-x64-Setup.exe"
echo Preparando OpenLP Boosted Preview 2...
copy /b /y "OpenLP.part00"+"OpenLP.part01"+"OpenLP.part02"+"OpenLP.part03"+"OpenLP.part04" "%EXE%.tmp" >nul || goto failed
certutil -hashfile "%EXE%.tmp" SHA256 | findstr /i /x "2af53a226dd4305b4a56a129228e1fcc3fdf6f64abebe54ac114b9d74158c9f1" >nul || goto failed
move /y "%EXE%.tmp" "%EXE%" >nul || goto failed
start "" "%EXE%"
popd
exit /b 0

:failed
echo No se pudo preparar el instalador. Extrae el ZIP completo a una carpeta con espacio disponible.
pause
popd
exit /b 1
