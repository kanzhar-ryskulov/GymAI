# GymAI Mobile

Flutter client app connected to the existing FastAPI backend.

## Current slice

- Sign in with an existing GymAI client account.
- View profile basics and the generated training and nutrition plan.
- Refresh data and sign out.

The access token is kept in memory for this first slice, so signing in is required again after closing the app.

## Run in Docker

The Flutter SDK and Android build tools run in the `mobile` container. The host does not need Flutter installed. From the repository root:

```bash
sudo docker compose up --build -d mobile
```

Open `http://localhost:5174` to view the Flutter app in a browser. Changes in `mobile/lib` are hot-reloaded by Flutter.

## Build Android APK in Docker

```bash
sudo docker compose run --rm mobile sh -lc 'flutter pub get && flutter build apk --dart-define=API_BASE_URL=http://10.0.2.2:8000'
```

The APK is written to `mobile/build/app/outputs/flutter-apk/app-release.apk`.

The default API URL is for an Android emulator. When building for a physical phone, replace it with the computer's LAN IP, for example `http://192.168.1.20:8000`, and make sure port 8000 is reachable from that phone. Plain HTTP is for local development only; deployed builds should use HTTPS. iOS builds still require Xcode on macOS.
