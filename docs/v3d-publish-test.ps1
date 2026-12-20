# v3d-publish-test.ps1 - lance la VM, cree une scene v3d, publish, et rapatrie le paquet.
# Serial TCP sur 127.0.0.1:4555 : on pilote le shell de la VM par socket.

$ErrorActionPreference = 'Stop'

if ($env:VIBEVM) { $VM = $env:VIBEVM } else { $VM = "$env:LOCALAPPDATA\Vibe Starter\resources\vm" }
$DISK    = "$env:USERPROFILE\Desktop\vibestarter-user.qcow2"
$PORT    = 4555
$LOGFILE = "$env:TEMP\v3d-serial-tcp.txt"

Remove-Item $LOGFILE -ErrorAction SilentlyContinue
if (-not (Test-Path $DISK)) { & "$VM\qemu-img.exe" create -f qcow2 $DISK 20G }

$a = @(
    '-M','q35,kernel-irqchip=on','-accel','whpx','-cpu','Haswell-v4',
    '-smp','2','-m','2048','-vga','none',
    '-kernel',"`"$VM\vmlinuz`"",'-initrd',"`"$VM\initrd.img`"",
    '-append','"root=/dev/vda rootfstype=squashfs ro console=ttyS0 init=/bin/bash"',
    '-drive',"`"file=$VM\vibestarter-guest.squashfs,format=raw,if=none,id=drive-vda,readonly=on,cache=writeback,aio=threads`"",
    '-device','virtio-blk-pci,drive=drive-vda,iothread=io-root','-object','iothread,id=io-root',
    '-drive',"`"file=$DISK,format=qcow2,if=none,id=drive-vdb,cache=writeback,aio=threads,discard=unmap`"",
    '-device','virtio-blk-pci,drive=drive-vdb,iothread=io-user','-object','iothread,id=io-user',
    '-nic','none',
    '-serial',"tcp:127.0.0.1:$PORT,server=on,wait=off",
    '-display','none','-no-reboot','-monitor','none'
)
$psi = New-Object System.Diagnostics.ProcessStartInfo
$psi.FileName = "$VM\qemu-system-x86_64.exe"
$psi.Arguments = ($a -join ' ')
$psi.UseShellExecute = $false
$psi.CreateNoWindow = $true
$p = [System.Diagnostics.Process]::Start($psi)
Write-Host "VM lancee, attente du boot (30 s)..."
Start-Sleep -Seconds 30

# --- connexion au serial TCP ------------------------------------------------
$client = New-Object System.Net.Sockets.TcpClient
$client.Connect('127.0.0.1', $PORT)
$stream = $client.GetStream()
$stream.ReadTimeout = 2000
$sw = New-Object System.IO.StreamWriter($stream)
$sw.AutoFlush = $true
$sr = New-Object System.IO.StreamReader($stream)
$sw.WriteLine("")
Start-Sleep -Milliseconds 500

$cmds = @(
    'mount -t proc proc /proc 2>/dev/null',
    'mount /dev/vdb /mnt && echo VDB_MOUNTED',
    'export PATH=/opt/vibestarter/bin:$PATH',
    'echo V3DVER $(v3d --version 2>&1)',
    'mkdir -p /mnt/work; cd /mnt/work; rm -rf /mnt/work/*',
    'v3d new 2>&1',
    'ls -la /mnt/work',
    'printf "mat stud color=#cccccc\nmat red color=#cc2233\nadd box a size=2,1,2\nadd box b size=0.5,0.5,0.5 at=0,0.75,0\npaint a stud\npaint b red\n" > build.v3',
    'cat build.v3',
    'echo RUNSTART; v3d run build.v3 2>&1; echo RUNEND',
    'ls -la /mnt/work',
    'echo PUBSTART; v3d publish pkg 2>&1; echo PUBEND',
    'echo TREE; find /mnt/work -type f | sort',
    'echo MANIFEST; cat /mnt/work/pkg/manifest.json 2>/dev/null | head -c 4000; echo MEOF',
    'echo ALLDONE'
)

$all = New-Object System.Collections.Generic.List[string]

foreach ($c in $cmds) {
    $sw.WriteLine($c)
    Start-Sleep -Milliseconds 1500
    while ($stream.DataAvailable) {
        $buf = New-Object byte[] 8192
        $n = $stream.Read($buf, 0, $buf.Length)
        if ($n -gt 0) { $all.Add([Text.Encoding]::ASCII.GetString($buf, 0, $n)) }
    }
    Start-Sleep -Milliseconds 300
    while ($stream.DataAvailable) {
        $buf = New-Object byte[] 8192
        $n = $stream.Read($buf, 0, $buf.Length)
        if ($n -gt 0) { $all.Add([Text.Encoding]::ASCII.GetString($buf, 0, $n)) }
    }
}
Start-Sleep -Seconds 3
while ($stream.DataAvailable) {
    $buf = New-Object byte[] 65536
    $n = $stream.Read($buf, 0, $buf.Length)
    if ($n -gt 0) { $all.Add([Text.Encoding]::ASCII.GetString($buf, 0, $n)) }
}

$txt = ($all -join '')
$txt = $txt -replace "`0", ''
Set-Content -Path $LOGFILE -Value $txt -Encoding UTF8

$sw.Close(); $stream.Close(); $client.Close()
if (-not $p.HasExited) { $p.Kill() }

Write-Host "=== sortie (filtree a partir de V3DVER) ==="
$idx = $txt.IndexOf('V3DVER')
if ($idx -lt 0) { $idx = 0 }
Write-Host $txt.Substring($idx)




