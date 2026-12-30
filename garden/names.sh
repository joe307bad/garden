# What the build scripts call the app: read from the one place that says so. Source it from the
# workspace's root. APP_ID can't change once the app is on TestFlight, so it is only an identifier.
APP_NAME=$(sed -n 's/^pub const NAME: str = "\(.*\)"$/\1/p' garden/app/name.blood)
# Uploads are 0.0.N, where N is also the build number; only `main` counts it.
APP_VERSION=${APP_VERSION:-$(sed -n 's/^pub const VERSION: str = "\(.*\)"$/\1/p' garden/app/name.blood)}
APP_ID=${APP_ID:-com.joebad.garden}
# target/release.txt is made by garden/notes.sh.
APP_FILES="target/release.txt $(ls docs/records/*.json | tr '\n' ' ')"
# The iPhone app also brings the authorities it trusts, because iOS doesn't tell an app: those that
# come with macOS. (/etc/ssl/cert.pem has fewer: some public sites can't be reached with it.)
PHONE_FILES="$APP_FILES target/cert.pem"
authorities() { security find-certificate -a -p /System/Library/Keychains/SystemRootCertificates.keychain > target/cert.pem; [ "$(grep -c BEGIN target/cert.pem)" -gt 100 ]; }
