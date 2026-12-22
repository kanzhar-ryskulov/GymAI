FROM kwop/flutter:3.47.8

WORKDIR /app

# Generate platform scaffolding in the image so Flutter and Android SDK do not
# need to be installed on the host machine.
RUN flutter create --platforms=android,ios,web --project-name gymai_mobile --org com.softjol /app

COPY pubspec.yaml /app/pubspec.yaml
COPY lib /app/lib

RUN flutter pub get \
    && sed -i 's/<application /<application android:usesCleartextTraffic="true" /' /app/android/app/src/main/AndroidManifest.xml

EXPOSE 5174

CMD ["sh", "-lc", "flutter pub get && flutter run -d web-server --web-hostname 0.0.0.0 --web-port 5174 --dart-define=API_BASE_URL=http://localhost:8000"]
