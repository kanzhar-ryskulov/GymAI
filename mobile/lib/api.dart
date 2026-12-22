import 'dart:async';
import 'dart:convert';

import 'package:http/http.dart' as http;

typedef JsonMap = Map<String, dynamic>;

class ApiException implements Exception {
  const ApiException(this.message, {this.statusCode});

  final String message;
  final int? statusCode;

  @override
  String toString() => message;
}

class GymApi {
  GymApi({String? baseUrl})
      : baseUrl = (baseUrl ?? const String.fromEnvironment(
          'API_BASE_URL',
          defaultValue: 'http://10.0.2.2:8000',
        )).replaceFirst(RegExp(r'/$'), '');

  final String baseUrl;
  final http.Client _client = http.Client();

  Future<dynamic> _request(
    String method,
    String path, {
    String? token,
    JsonMap? body,
  }) async {
    try {
      final request = http.Request(method, Uri.parse('$baseUrl$path'));
      request.headers['Accept'] = 'application/json';
      if (token != null) {
        request.headers['Authorization'] = 'Bearer $token';
      }
      if (body != null) {
        request.headers['Content-Type'] = 'application/json';
        request.body = jsonEncode(body);
      }

      final streamed = await _client.send(request).timeout(const Duration(seconds: 20));
      final response = await http.Response.fromStream(streamed);
      final raw = utf8.decode(response.bodyBytes);
      final decoded = raw.isEmpty ? null : jsonDecode(raw);
      if (response.statusCode < 200 || response.statusCode >= 300) {
        final detail = decoded is Map ? decoded['detail'] : null;
        throw ApiException(
          detail is String ? detail : 'Ошибка сервера (${response.statusCode})',
          statusCode: response.statusCode,
        );
      }
      return decoded;
    } on ApiException {
      rethrow;
    } on TimeoutException {
      throw const ApiException('Сервер долго не отвечает. Проверь сеть и попробуй ещё раз.');
    } on http.ClientException {
      throw const ApiException('Не удалось подключиться к GymAI. Проверь адрес API и сеть.');
    } on FormatException {
      throw const ApiException('Сервер вернул ответ в неизвестном формате.');
    }
  }

  Future<String> signIn(String email, String password) async {
    final json = await _request('POST', '/auth/login', body: {
      'email': email.trim(),
      'password': password,
    }) as JsonMap;
    return json['access_token'] as String;
  }

  Future<SessionUser> currentUser(String token) async {
    final json = await _request('GET', '/auth/me', token: token) as JsonMap;
    return SessionUser.fromJson(json);
  }

  Future<ClientProfile> profile(String token) async {
    final json = await _request('GET', '/client/profile', token: token) as JsonMap;
    return ClientProfile.fromJson(json);
  }

  Future<ClientProgram?> program(String token) async {
    try {
      final json = await _request('GET', '/client/program', token: token) as JsonMap;
      return ClientProgram.fromJson(json);
    } on ApiException catch (error) {
      if (error.statusCode == 404) return null;
      rethrow;
    }
  }

  Future<void> generateProgram(String token) async {
    await _request('POST', '/client/program/generate', token: token);
  }

  void close() => _client.close();
}

class SessionUser {
  const SessionUser({required this.fullName, required this.email, required this.role});

  final String fullName;
  final String email;
  final String role;

  factory SessionUser.fromJson(JsonMap json) => SessionUser(
        fullName: json['full_name'] as String? ?? 'Участник GymAI',
        email: json['email'] as String? ?? '',
        role: json['role'] as String? ?? 'client',
      );
}

class ClientProfile {
  const ClientProfile({
    required this.fullName,
    required this.goal,
    required this.level,
    required this.daysPerWeek,
    required this.heightCm,
    this.weightKg,
  });

  final String fullName;
  final String goal;
  final String level;
  final int daysPerWeek;
  final int heightCm;
  final double? weightKg;

  factory ClientProfile.fromJson(JsonMap json) => ClientProfile(
        fullName: json['full_name'] as String? ?? 'Участник GymAI',
        goal: json['goal'] as String? ?? 'maintenance',
        level: json['level'] as String? ?? 'beginner',
        daysPerWeek: (json['days_per_week'] as num?)?.toInt() ?? 0,
        heightCm: (json['height_cm'] as num?)?.toInt() ?? 0,
        weightKg: (json['weight_kg'] as num?)?.toDouble(),
      );
}

class ClientProgram {
  const ClientProgram({required this.name, required this.workoutDays, required this.mealPlans});

  final String name;
  final List<WorkoutDay> workoutDays;
  final List<MealPlan> mealPlans;

  MealPlan? get latestMealPlan => mealPlans.isEmpty ? null : mealPlans.last;

  factory ClientProgram.fromJson(JsonMap json) => ClientProgram(
        name: json['name'] as String? ?? 'Программа тренировок',
        workoutDays: (json['workout_days'] as List<dynamic>? ?? const [])
            .map((item) => WorkoutDay.fromJson(item as JsonMap))
            .toList(),
        mealPlans: (json['meal_plans'] as List<dynamic>? ?? const [])
            .map((item) => MealPlan.fromJson(item as JsonMap))
            .toList(),
      );
}

class WorkoutDay {
  const WorkoutDay({required this.title, required this.dayOfWeek, required this.items});

  final String title;
  final int dayOfWeek;
  final List<WorkoutItem> items;

  factory WorkoutDay.fromJson(JsonMap json) => WorkoutDay(
        title: json['title'] as String? ?? 'Тренировка',
        dayOfWeek: (json['day_of_week'] as num?)?.toInt() ?? 1,
        items: (json['workout_items'] as List<dynamic>? ?? const [])
            .map((item) => WorkoutItem.fromJson(item as JsonMap))
            .toList(),
      );
}

class WorkoutItem {
  const WorkoutItem({
    required this.name,
    required this.muscleGroup,
    required this.description,
    required this.sets,
    required this.repetitions,
    required this.restSeconds,
  });

  final String name;
  final String muscleGroup;
  final String description;
  final int sets;
  final int repetitions;
  final int restSeconds;

  factory WorkoutItem.fromJson(JsonMap json) {
    final exercise = json['exercise'] as JsonMap? ?? const {};
    return WorkoutItem(
      name: exercise['name'] as String? ?? 'Упражнение',
      muscleGroup: exercise['muscle_group'] as String? ?? '',
      description: exercise['description'] as String? ?? '',
      sets: (json['sets'] as num?)?.toInt() ?? 3,
      repetitions: (json['repetitions'] as num?)?.toInt() ?? 10,
      restSeconds: (json['rest_seconds'] as num?)?.toInt() ?? 60,
    );
  }
}

class MealPlan {
  const MealPlan({
    required this.calories,
    required this.protein,
    required this.fat,
    required this.carbs,
    required this.menu,
  });

  final int calories;
  final double protein;
  final double fat;
  final double carbs;
  final String menu;

  factory MealPlan.fromJson(JsonMap json) => MealPlan(
        calories: (json['calories'] as num?)?.toInt() ?? 0,
        protein: (json['protein_grams'] as num?)?.toDouble() ?? 0,
        fat: (json['fat_grams'] as num?)?.toDouble() ?? 0,
        carbs: (json['carbs_grams'] as num?)?.toDouble() ?? 0,
        menu: json['menu_example'] as String? ?? '',
      );
}
