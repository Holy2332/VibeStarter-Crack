@echo off
rem Lance la VM VibeStarter a la main (Ubuntu 24.04, squashfs read-only).
rem Aucun compte, aucun reseau : console serie uniquement.
rem
rem Prerequis : rien. Le qcow2 utilisateur est cree automatiquement.
setlocal
set VM=C:\Users\Administrateur\AppData\Local\Vibe Starter\resources\vm
set DISK=%USERPROFILE%\Desktop\vibestarter-user.qcow2

if not exist "%DISK%" (
  echo Creation du disque utilisateur...
  "%VM%\qemu-img.exe" create -f qcow2 "%DISK%" 20G
)

echo Lancement de la VM (console serie). Ctrl+A puis X pour quitter.
echo.
"%VM%\qemu-system-x86_64.exe" ^
  -M q35,kernel-irqchip=on ^
  -accel whpx ^
  -cpu Haswell-v4 ^
  -smp 2 ^
  -m 2048 ^
  -kernel "%VM%\vmlinuz" ^
  -initrd "%VM%\initrd.img" ^
  -append "root=/dev/vda rootfstype=squashfs ro console=ttyS0 systemd.unit=multi-user.target loglevel=3 systemd.show_status=0 rd.udev.log_level=3 no_timer_check" ^
  -object iothread,id=io-root ^
  -object iothread,id=io-user ^
  -drive "file=%VM%\vibestarter-guest.squashfs,format=raw,if=none,id=drive-vda,readonly=on,cache=writeback,aio=threads" ^
  -device "virtio-blk-pci,drive=drive-vda,iothread=io-root" ^
  -drive "file=%DISK%,format=qcow2,if=none,id=drive-vdb,cache=writeback,aio=threads,discard=unmap" ^
  -device "virtio-blk-pci,drive=drive-vdb,iothread=io-user" ^
  -nic none ^
  -nographic ^
  -no-reboot
endlocal
