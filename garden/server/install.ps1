# Sets up a server for Garden with Docker Desktop on Windows: Garden itself, Keycloak for signing in, and a web server in front.
#   irm https://github.com/joe307bad/garden/releases/latest/download/install.ps1 -OutFile install.ps1; ./install.ps1
# Run it again to update; the data stays. The same as install.sh for Linux and Mac.
param([Parameter(Position = 0)][ValidateSet('install', 'status', 'logs', 'backup', 'restore', 'remove', 'help')][string]$Do = 'install',
      [Parameter(Position = 1)][string]$File, [string]$Address, [string]$Port, [string]$Person, [switch]$Yes)
$ErrorActionPreference = 'Stop'
function Stop-Here($why) { [Console]::Error.WriteLine("install: $why"); exit 1 }
$homeDir = if ($env:USERPROFILE) { $env:USERPROFILE } else { $env:HOME }
$dir = if ($env:GARDEN_FOLDER) { $env:GARDEN_FOLDER } else { Join-Path $homeDir 'garden-server' }
$image = if ($env:GARDEN_IMAGE) { $env:GARDEN_IMAGE } else { 'ghcr.io/joe307bad/garden:latest' }
$box = 'caddy:2.10-alpine'
$volumes = @('-v', 'garden_garden:/v/garden', '-v', 'garden_logins:/v/logins', '-v', 'garden_certificates:/v/certificates')
if ($Do -eq 'help') {
    Write-Output 'usage: install.ps1 [-Address ADDRESS] [-Port PORT] [-Person NAME]    sets the server up, or updates it'
    Write-Output '       install.ps1 status | logs | backup FILE | restore FILE | remove'
    Write-Output "Its files are in $dir, or in `$env:GARDEN_FOLDER."
    exit
}
if (-not (Get-Command docker -ErrorAction SilentlyContinue)) { Stop-Here 'this needs Docker: https://docs.docker.com/get-started/get-docker/' }
# Programs that fail are looked at one by one, not as errors of this script.
$ErrorActionPreference = 'Continue'
docker info *> $null; if ($LASTEXITCODE) { Stop-Here "Docker isn't running" }
docker compose version *> $null; if ($LASTEXITCODE) { Stop-Here 'this needs Docker Compose 2: https://docs.docker.com/compose/install/' }
function Compose { docker compose --project-directory $dir @args }
function Kept($name) { foreach ($l in Get-Content (Join-Path $dir '.env')) { if ($l.StartsWith("$name=")) { return $l.Substring($name.Length + 1) } } }
function Wait-Ready {
    for ($n = 0; ; $n++) {
        Compose exec -T web wget -q -O /dev/null http://keycloak:8080/realms/garden *> $null
        if (-not $LASTEXITCODE) { Compose exec -T web nc -z garden 8437 *> $null; if (-not $LASTEXITCODE) { break } }
        if ($n -gt 150) { Stop-Here "it didn't start within five minutes; see: install.ps1 logs" }
        Start-Sleep 2
    }
}
$there = Test-Path (Join-Path $dir 'compose.yaml')
if ($Do -in 'status', 'logs', 'backup', 'remove' -and -not $there) { Stop-Here "there is no server in $dir" }
if ($Do -in 'backup', 'restore' -and -not $File) { Stop-Here "say which file: install.ps1 $Do FILE" }
$first = $false
switch ($Do) {
    'status' { Compose ps --format 'table {{.Service}}\t{{.Status}}'; Write-Output "`nAddress: $(Kept GARDEN_URL)"; exit }
    'logs' { Compose logs --no-log-prefix --tail 100 garden; exit }
    'backup' {
        if (Test-Path $File) { Stop-Here "$File is there already" }
        New-Item -ItemType File $File | Out-Null; $full = (Resolve-Path $File).Path
        Compose stop -t 20 *> $null
        # Written inside the container: Windows PowerShell would change the bytes of a pipe.
        docker run --rm @volumes -v "${dir}:/v/folder:ro" -v "$(Split-Path $full):/out" $box tar -C /v -czf "/out/$(Split-Path $full -Leaf)" garden logins certificates folder
        $bad = $LASTEXITCODE; Compose start *> $null
        if ($bad) { Remove-Item $full; Stop-Here 'the backup failed' }
        Wait-Ready
        Write-Output "Everything is in $full. It holds passwords: keep it as safe as the server."; exit
    }
    'restore' {
        if (-not (Test-Path $File)) { Stop-Here "there is no $File" }
        $full = (Resolve-Path $File).Path; $in = @('-v', "$(Split-Path $full):/in:ro"); $name = "/in/$(Split-Path $full -Leaf)"
        docker run --rm @in $box gzip -t $name *> $null; if ($LASTEXITCODE) { Stop-Here "$File isn't a whole backup" }
        if (-not $Yes -and (Read-Host 'What this server has now will be deleted. Type yes to go on') -ne 'yes') { Stop-Here 'nothing was changed' }
        if ($there) { Compose down -t 20 *> $null }
        New-Item -ItemType Directory -Force $dir | Out-Null
        docker run --rm @in @volumes -v "${dir}:/v/folder" $box sh -c "rm -rf /v/garden/* /v/logins/* /v/certificates/* && tar -C /v -xzf '$name'"
        if ($LASTEXITCODE) { Stop-Here "the backup can't be put back" }
    }
    'remove' {
        Compose down -t 20 *> $null; Write-Output 'The server is stopped and taken away.'
        if ($Yes -or (Read-Host 'Delete its data too: every ticket, result and login? Type yes to delete') -eq 'yes') {
            docker volume rm garden_garden garden_logins garden_certificates *> $null
            foreach ($f in 'compose.yaml', 'Caddyfile', 'realm.json', '.env') { Remove-Item (Join-Path $dir $f) -Force -ErrorAction SilentlyContinue }
            Write-Output 'Its data is deleted.'
        } else { Write-Output 'Its data is still here. Run this script again and it goes on where it was.' }
        exit
    }
    'install' {
        $first = -not (Test-Path (Join-Path $dir '.env'))
        if ($first -and -not $Address) { $Address = Read-Host "The address people will type, such as garden.example.com or this machine's IP address" }
        if ($first -and -not $Address) { Stop-Here 'say which address: install.ps1 -Address ADDRESS' }
        New-Item -ItemType Directory -Force $dir | Out-Null
        # Only its owner may read the passwords.
        if ($env:OS -eq 'Windows_NT') { icacls $dir /inheritance:r /grant:r "$($env:USERNAME):(OI)(CI)F" *> $null }
        docker pull -q $image *> $null
        if ($LASTEXITCODE) { docker image inspect $image *> $null; if ($LASTEXITCODE) { Stop-Here "$image can't be fetched" } }
        $more = @('--image', $image)
        if ($Address) { $more += '--address', $Address }; if ($Port) { $more += '--port', $Port }; if ($Person) { $more += '--person', $Person }
        docker run --rm --user 0:0 -v "${dir}:/server" $image setup /server @more
        if ($LASTEXITCODE) { exit 1 }
    }
}
Write-Output 'Starting Garden and Keycloak; the first time takes a few minutes.'
Compose pull -q --ignore-pull-failures *> $null
$said = Compose up -d --remove-orphans --quiet-pull 2>&1; if ($LASTEXITCODE) { $said | Select-Object -Last 5; Stop-Here "Docker couldn't start it" }
$url = Kept GARDEN_URL; $bare = $url -replace '^https://', ''
Wait-Ready
Write-Output "`nGarden is running at $url`n"
Write-Output "  In the apps: Settings, Server, type $bare and press Sign In."
Write-Output "  On an agent's machine: garden mcp --server $bare"
if ($first) { Write-Output "`n  Sign in as $(Kept FIRST_PERSON) with the password $(Kept FIRST_PASSWORD) and choose one of your own then." }
Write-Output "`n  Add people at $url/admin/ as admin; the password is ADMIN_PASSWORD in $(Join-Path $dir '.env')"
if ($url.StartsWith('http://')) { Write-Output "`n  Nothing is encrypted at this address: use it only on a network you trust." }
