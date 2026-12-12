$secure = Read-Host "Пароль PostgreSQL" -AsSecureString
$plain = [Runtime.InteropServices.Marshal]::PtrToStringAuto([Runtime.InteropServices.Marshal]::SecureStringToBSTR($secure))
$env:TEENWORK_DB_PASSWORD = $plain