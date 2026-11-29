@echo off
setlocal
pushd "%~dp0" || exit /b 1
set "EXE=OpenLP-Boosted-v4.0.0-boosted.3-Windows-x64-Setup.exe"
echo Preparando OpenLP Boosted Preview 3...
copy /b /y "OpenLP.part00"+"OpenLP.part01"+"OpenLP.part02"+"OpenLP.part03"+"OpenLP.part04"+"OpenLP.part05"+"OpenLP.part06" "%EXE%.tmp" >nul || goto failed
certutil -hashfile "%EXE%.tmp" SHA256 | findstr /i /x "aac98e39d298eb2128ebe6310892fcaf0151b0d561df01771444cda3f3ecd6a9" >nul || goto failed
move /y "%EXE%.tmp" "%EXE%" >nul || goto failed
start "" "%EXE%"
popd
exit /b 0

:failed
echo No se pudo preparar el instalador. Extrae el ZIP completo y revisa el espacio disponible.
pause
popd
exit /b 1
