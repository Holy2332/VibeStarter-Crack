@echo off
rem Lance la VM VibeStarter a la main (Ubuntu 24.04, squashfs read-only).
rem Aucun compte, aucun reseau : console serie uniquement.
rem
rem Prerequis : les fichiers de la VM, dans le dossier "vm" de VibeStarter.
rem   Par defaut : %LOCALAPPDATA%\Vibe Starter\resources\vm
rem   Surchargeable : set VIBEVM=C:\un\autre\dossier
rem
rem Le qcow2 utilisateur est cree automatiquement sur le bureau.
setlocal
if "%VIBEVM%"=="" set "VIBEVM=%LOCALAPPDATA%\Vibe Starter\resources\vm"
set DISK=%USERPROFILE%\Desktop\vibestarter-user.qcow2

if not exist "%VIBEVM%\vibestarter-guest.squashfs" (
  echo Fichiers VM introuvables dans "%VIBEVM%".
  echo Installe VibeStarter, ou fais: set VIBEVM=C:\chemin\vers\vm
  pause
  exit /b 1
)

if not exist "%DISK%" (
  echo Creation du disque utilisateur...
  "%VIBEVM%\qemu-img.exe" create -f qcow2 "%DISK%" 20G
)

echo Lancement de la VM (console serie). Ctrl+A puis X pour quitter.
echo.
"%VIBEVM%\qemu-system-x86_64.exe" ^
  -M q35,kernel-irqchip=on ^
  -accel whpx ^
  -cpu Haswell-v4 ^
  -smp 2 ^
  -m 2048 ^
  -kernel "%VIBEVM%\vmlinuz" ^
  -initrd "%VIBEVM%\initrd.img" ^
  -append "root=/dev/vda rootfstype=squashfs ro console=ttyS0 systemd.unit=multi-user.target loglevel=3 systemd.show_status=0 rd.udev.log_level=3 no_timer_check" ^
  -object iothread,id=io-root ^
  -object iothread,id=io-user ^
  -drive "file=%VIBEVM%\vibestarter-guest.squashfs,format=raw,if=none,id=drive-vda,readonly=on,cache=writeback,aio=threads" ^
  -device "virtio-blk-pci,drive=drive-vda,iothread=io-root" ^
  -drive "file=%DISK%,format=qcow2,if=none,id=drive-vdb,cache=writeback,aio=threads,discard=unmap" ^
  -device "virtio-blk-pci,drive=drive-vdb,iothread=io-user" ^
  -nic none ^
  -nographic ^
  -no-reboot
endlocal
