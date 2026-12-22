# 내 PC 에서 화면을 빌드해 서버에 올립니다.
# 사용법: powershell -ExecutionPolicy Bypass -File deploy\upload-frontend.ps1 -Server <서버 IP> -Key <키.pem 경로>
param(
    [Parameter(Mandatory = $true)][string]$Server,
    [Parameter(Mandatory = $true)][string]$Key
)
$ErrorActionPreference = 'Stop'

function Assert-Success([string]$Step) {
    if ($LASTEXITCODE -ne 0) { throw "$Step 실패 (종료 코드 $LASTEXITCODE)" }
}

$Key = (Resolve-Path -LiteralPath $Key).Path
$Target = "ubuntu@$Server"

Push-Location (Join-Path $PSScriptRoot '..\frontend')
try {
    # 화면과 API 가 같은 주소인 구성이므로 frontend/.env 값과 상관없이 고정
    $env:VITE_API_BASE = '/api/v1'
    npm ci
    Assert-Success 'npm ci'
    npm run build
    Assert-Success '빌드'

    # 새 폴더에 다 올린 뒤 한 번에 바꿔, 올리는 동안 화면이 깨지지 않게 함
    ssh -i $Key $Target 'rm -rf /srv/moi/frontend/dist.new'
    Assert-Success '서버 접속'
    scp -i $Key -r dist "${Target}:/srv/moi/frontend/dist.new"
    Assert-Success '업로드'
    ssh -i $Key $Target 'cd /srv/moi/frontend && chmod -R a+rX dist.new && rm -rf dist && mv dist.new dist'
    Assert-Success '교체'
    Write-Host '화면 업로드 완료'
}
finally {
    Remove-Item Env:VITE_API_BASE -ErrorAction SilentlyContinue
    Pop-Location
}
