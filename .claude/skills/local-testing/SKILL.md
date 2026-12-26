---
name: local-testing
description: Run the web, the Android emulator and the iOS Simulator against the LOCAL backend so the user (or Claude) can test a ticket by hand - start the stack, point each client at local, trust the mkcert CA, resolve the local host names, install the dev builds, register their operations, sign in with the development login. Use when the user asks to test in local, "abrí el emulador apuntando a local", "probemos en local", or before a manual check of a ticket on the three clients.
---

# Testing by hand in local

The three clients talk to the backend behind the shared local Traefik, with the mkcert
certificate. Host names are never fixed in tracked files (CLAUDE.md): they come from
each project's `.env`. Today `BACKEND_HOST` is `api.local-fulbito`, `WEB_HOST`
`local-fulbito`, and the images host `img.local-fulbito`; read the names from the
`.env` files, never print secret values.

```mermaid
flowchart LR
    W[Web browser] --> T[Traefik + mkcert]
    I[iOS Simulator] --> T
    A[Android emulator] -- 10.0.2.2 --> T
    T --> B[backend + worker]
    T --> WEB[web dev server]
```

## 1. Backend (always first)

From `backend/`:

```bash
docker compose up -d
docker compose ps
```

`migrate` applies the migrations, then `backend` and `worker` start. After a code
change the backend reloads by itself; the worker needs `docker compose restart worker`.
If Docker (OrbStack) does not answer, ask the user to restart it.

## 2. Web

From `web/`: `docker compose up -d` serves `https://$WEB_HOST` (dev server).

- The web registers its trusted operations when it starts (`src/instrumentation.ts`,
  the log says `registered: N, M new`). **After adding or changing a web operation,
  restart the web container** (`docker compose restart web`), or the backend answers
  "Only the registered operations of each client build run."
- The user's browser trusts the mkcert CA. Headless Playwright does not:
  `ignoreHTTPSErrors: true`.
- Sign in with the development login (local only, seeded test users "Jugador N").

## 3. iOS Simulator

The Simulator uses the Mac's `/etc/hosts`, so the local host names already resolve.

1. Boot the simulator (since Xcode 27 its window is the `DeviceHub` app, not
   `Simulator`) and trust the mkcert CA once per simulator (it survives reboots; repeating is harmless):
   ```bash
   xcrun simctl boot "iPhone 17" 2>/dev/null; open -a DeviceHub
   xcrun simctl bootstatus "iPhone 17" -b
   xcrun simctl keychain booted add-root-cert "$(mkcert -CAROOT)/rootCA.pem"
   ```
2. Point the app at local: in `ios/.env` set `BACKEND_URL` to
   `https://<BACKEND_HOST>/graphql` (the value of `BACKEND_HOST` in `web/.env` or
   `backend/.env`). Keep a copy of the previous line in the session scratchpad to
   switch back to staging.
3. Build, install and open, from `ios/`:
   ```bash
   xcodegen generate
   xcodebuild build -project App.xcodeproj -scheme App \
     -destination 'platform=iOS Simulator,name=iPhone 17,OS=27.2' \
     -derivedDataPath .build/xcode -quiet
   xcrun simctl install booted .build/xcode/Build/Products/Debug-iphonesimulator/App.app
   xcrun simctl launch booted "$(grep ^APP_BUNDLE_ID= .env | cut -d= -f2)"
   ```
   `xcodegen generate` writes `BACKEND_URL` into `Config/Local.xcconfig`.
   The first launch after a reinstall may show the system alert "Cambiaste el ícono
   de ..." (the bundled app icon); it closes with OK.
4. Dark mode: `xcrun simctl ui booted appearance dark` (`light` to go back).
   Screenshot: `xcrun simctl io booted screenshot <scratchpad>/ios.png`.

## 4. Android emulator

The emulator does not read the Mac's `/etc/hosts` and does not trust the mkcert CA;
`10.0.2.2` is the Mac seen from the emulator. Use the rooted AVD `API36root`
(Google APIs image, no Play Store) and mount a hosts file and the CA in memory. The
mounts are lost when the emulator reboots: repeat steps 1 to 3 after each boot.

1. Start it and become root:
   ```bash
   ADB=~/Library/Android/sdk/platform-tools/adb
   nohup ~/Library/Android/sdk/emulator/emulator -avd API36root -no-snapshot-save >/dev/null 2>&1 &
   $ADB wait-for-device
   until [ "$($ADB shell getprop sys.boot_completed | tr -d '\r')" = 1 ]; do sleep 3; done
   $ADB root; sleep 3; $ADB wait-for-device; $ADB shell id
   ```
   Go on only when `id` says `uid=0(root)`; otherwise `chcon` fails with
   "Permission denied".
2. Prepare the CA and the hosts file in the session scratchpad (`S`):
   ```bash
   CA="$(mkcert -CAROOT)/rootCA.pem"
   H=$(openssl x509 -inform PEM -subject_hash_old -in "$CA" -noout)
   cp "$CA" $S/$H.0
   printf '127.0.0.1 localhost\n::1 ip6-localhost\n10.0.2.2 <BACKEND_HOST> <WEB_HOST> <IMAGES_HOST>\n' > $S/hosts
   $ADB push $S/$H.0 /data/local/tmp/; $ADB push $S/hosts /data/local/tmp/hosts
   ```
3. Mount them for every app (the system CAs live in the Conscrypt APEX since API 34,
   so they are bind-mounted inside the mount namespaces of init and the zygotes):
   ```bash
   $ADB shell <<EOF
   set -e
   rm -rf /data/local/tmp/cacerts; mkdir -p /data/local/tmp/cacerts
   cp /apex/com.android.conscrypt/cacerts/* /data/local/tmp/cacerts/
   cp /data/local/tmp/$H.0 /data/local/tmp/cacerts/
   chmod 644 /data/local/tmp/cacerts/* /data/local/tmp/hosts
   chcon u:object_r:system_file:s0 /data/local/tmp/cacerts/* /data/local/tmp/hosts
   for P in 1 \$(pidof zygote) \$(pidof zygote64); do
     nsenter --mount=/proc/\$P/ns/mnt -- sh -c 'mount --bind /data/local/tmp/cacerts /apex/com.android.conscrypt/cacerts; mount --bind /data/local/tmp/hosts /system/etc/hosts'
   done
   grep -c . /system/etc/hosts; ls /apex/com.android.conscrypt/cacerts | grep -c $H
   EOF
   ```
   It prints `3` and `1` when both mounts took.
4. Point the app at local: in `android/.env` set `BACKEND_URL` to
   `https://<BACKEND_HOST>/graphql`, keeping a copy of the previous line in the
   scratchpad. Install and open, from `android/`:
   ```bash
   ./gradlew -q :app:installDebug
   APP=$(grep ^APP_ID= .env | cut -d= -f2)
   $ADB shell am force-stop $APP; $ADB shell am start -n $APP/app.base.MainActivity
   ```
5. Drive it with `adb shell input tap X Y` (find bounds with
   `adb shell uiautomator dump` and `adb shell cat /sdcard/window_dump.xml`); dark mode
   with `adb shell cmd uimode night yes` (`no` to go back); screenshot with
   `adb exec-out screencap -p > <scratchpad>/android.png`.

Never install on the user's physical phone unless they ask at that moment.

## 5. Register the mobile operations

Each Android and iOS debug build sends its trusted operations; after a new or changed
operation (or a new build number), from the workspace root:

```bash
python3 scripts/register_operations.py local
```

It prints `android build N: X operations, Y new` and the same for iOS.

## 6. Data to test with

- Sign in with the development login in each client (seeded "Jugador N" users).
- Build a state through the real API rather than SQL when possible: a script in the
  scratchpad that signs in through the development login and calls the mutations
  (see `docs/agent/bug-reproduction.md` for headers and settings).
- Deleting local data (rows, never volumes) is the user's call; `docker compose down -v`
  always asks first (CLAUDE.md rule 7).

## 7. Back to staging

Restore `BACKEND_URL` in `android/.env` and `ios/.env` from the scratchpad copies, then
reinstall (`./gradlew :app:installDebug`; `xcodegen generate` and the iOS build). The
staging operations are registered with `scripts/register_operations.py staging`.
