import 'package:flutter/material.dart';

import 'api.dart';

const _lime = Color(0xFFD7F56D);
const _ink = Color(0xFF252A21);
const _muted = Color(0xFF777E70);

void main() => runApp(const GymAiApp());

class GymAiApp extends StatefulWidget {
  const GymAiApp({super.key});

  @override
  State<GymAiApp> createState() => _GymAiAppState();
}

class _GymAiAppState extends State<GymAiApp> {
  final GymApi _api = GymApi();
  String? _token;
  SessionUser? _user;
  ClientProfile? _profile;
  ClientProgram? _program;
  int _tab = 0;
  bool _loading = false;
  String? _error;

  @override
  void dispose() {
    _api.close();
    super.dispose();
  }

  Future<void> _signIn(String email, String password) async {
    setState(() {
      _loading = true;
      _error = null;
    });
    try {
      final token = await _api.signIn(email, password);
      final user = await _api.currentUser(token);
      if (user.role != 'client') {
        throw const ApiException('В мобильном приложении пока доступен вход только для клиентов.');
      }
      final profile = await _api.profile(token);
      final program = await _api.program(token);
      if (!mounted) return;
      setState(() {
        _token = token;
        _user = user;
        _profile = profile;
        _program = program;
        _tab = 0;
      });
    } on ApiException catch (error) {
      if (mounted) setState(() => _error = error.message);
    } finally {
      if (mounted) setState(() => _loading = false);
    }
  }

  Future<void> _refresh() async {
    final token = _token;
    if (token == null) return;
    setState(() {
      _loading = true;
      _error = null;
    });
    try {
      final profile = await _api.profile(token);
      final program = await _api.program(token);
      if (mounted) setState(() {
        _profile = profile;
        _program = program;
      });
    } on ApiException catch (error) {
      if (mounted) setState(() => _error = error.message);
    } finally {
      if (mounted) setState(() => _loading = false);
    }
  }

  Future<void> _createProgram() async {
    final token = _token;
    if (token == null) return;
    setState(() {
      _loading = true;
      _error = null;
    });
    try {
      await _api.generateProgram(token);
      final program = await _api.program(token);
      if (mounted) setState(() {
        _program = program;
        _tab = 1;
      });
    } on ApiException catch (error) {
      if (mounted) setState(() => _error = error.message);
    } finally {
      if (mounted) setState(() => _loading = false);
    }
  }

  void _signOut() => setState(() {
        _token = null;
        _user = null;
        _profile = null;
        _program = null;
        _error = null;
      });

  @override
  Widget build(BuildContext context) {
    const seed = Color(0xFF8EAC3B);
    return MaterialApp(
      title: 'GymAI',
      debugShowCheckedModeBanner: false,
      theme: ThemeData(
        useMaterial3: true,
        colorScheme: ColorScheme.fromSeed(seedColor: seed, surface: const Color(0xFFF7F8F5)),
        scaffoldBackgroundColor: const Color(0xFFF7F8F5),
        appBarTheme: const AppBarTheme(backgroundColor: Color(0xFFF7F8F5), foregroundColor: _ink),
      ),
      home: _token == null
          ? LoginPage(onSignIn: _signIn, loading: _loading, error: _error)
          : ClientShell(
              user: _user!,
              profile: _profile!,
              program: _program,
              selectedTab: _tab,
              loading: _loading,
              error: _error,
              onTabChanged: (value) => setState(() => _tab = value),
              onRefresh: _refresh,
              onCreateProgram: _createProgram,
              onSignOut: _signOut,
            ),
    );
  }
}

class LoginPage extends StatefulWidget {
  const LoginPage({required this.onSignIn, required this.loading, this.error, super.key});

  final Future<void> Function(String email, String password) onSignIn;
  final bool loading;
  final String? error;

  @override
  State<LoginPage> createState() => _LoginPageState();
}

class _LoginPageState extends State<LoginPage> {
  final _formKey = GlobalKey<FormState>();
  final _email = TextEditingController();
  final _password = TextEditingController();
  bool _obscure = true;

  @override
  void dispose() {
    _email.dispose();
    _password.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      body: SafeArea(
        child: Center(
          child: SingleChildScrollView(
            padding: const EdgeInsets.all(22),
            child: ConstrainedBox(
              constraints: const BoxConstraints(maxWidth: 460),
              child: Form(
                key: _formKey,
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.stretch,
                  children: [
                    const _Brand(),
                    const SizedBox(height: 46),
                    const Text('Тренируйся\nв своём ритме.',
                        style: TextStyle(fontSize: 36, height: 1.05, fontWeight: FontWeight.w800, letterSpacing: -1.5)),
                    const SizedBox(height: 10),
                    const Text('Войди, чтобы увидеть свой план и прогресс.',
                        style: TextStyle(color: _muted, fontSize: 15, height: 1.45)),
                    const SizedBox(height: 28),
                    TextFormField(
                      controller: _email,
                      keyboardType: TextInputType.emailAddress,
                      textInputAction: TextInputAction.next,
                      autofillHints: const [AutofillHints.username, AutofillHints.email],
                      decoration: const InputDecoration(labelText: 'Электронная почта', prefixIcon: Icon(Icons.mail_outline)),
                      validator: (value) => value == null || !value.contains('@') ? 'Укажи корректную почту' : null,
                    ),
                    const SizedBox(height: 12),
                    TextFormField(
                      controller: _password,
                      obscureText: _obscure,
                      textInputAction: TextInputAction.done,
                      autofillHints: const [AutofillHints.password],
                      onFieldSubmitted: (_) => _submit(),
                      decoration: InputDecoration(
                        labelText: 'Пароль',
                        prefixIcon: const Icon(Icons.lock_outline),
                        suffixIcon: IconButton(
                          tooltip: _obscure ? 'Показать пароль' : 'Скрыть пароль',
                          onPressed: () => setState(() => _obscure = !_obscure),
                          icon: Icon(_obscure ? Icons.visibility_outlined : Icons.visibility_off_outlined),
                        ),
                      ),
                      validator: (value) => value == null || value.isEmpty ? 'Введи пароль' : null,
                    ),
                    if (widget.error != null) ...[
                      const SizedBox(height: 14),
                      _ErrorBanner(message: widget.error!),
                    ],
                    const SizedBox(height: 18),
                    FilledButton(
                      onPressed: widget.loading ? null : _submit,
                      style: FilledButton.styleFrom(
                        backgroundColor: _ink,
                        foregroundColor: Colors.white,
                        minimumSize: const Size.fromHeight(54),
                        shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(14)),
                      ),
                      child: widget.loading
                          ? const SizedBox.square(dimension: 22, child: CircularProgressIndicator(strokeWidth: 2, color: _lime))
                          : const Text('Войти', style: TextStyle(fontWeight: FontWeight.w700, fontSize: 15)),
                    ),
                    const SizedBox(height: 14),
                    const Text('Войди с аккаунтом клиента GymAI.',
                        textAlign: TextAlign.center, style: TextStyle(color: _muted, fontSize: 12)),
                  ],
                ),
              ),
            ),
          ),
        ),
      ),
    );
  }

  void _submit() {
    if (_formKey.currentState?.validate() ?? false) {
      widget.onSignIn(_email.text, _password.text);
    }
  }
}

class ClientShell extends StatelessWidget {
  const ClientShell({
    required this.user,
    required this.profile,
    required this.program,
    required this.selectedTab,
    required this.loading,
    required this.error,
    required this.onTabChanged,
    required this.onRefresh,
    required this.onCreateProgram,
    required this.onSignOut,
    super.key,
  });

  final SessionUser user;
  final ClientProfile profile;
  final ClientProgram? program;
  final int selectedTab;
  final bool loading;
  final String? error;
  final ValueChanged<int> onTabChanged;
  final Future<void> Function() onRefresh;
  final Future<void> Function() onCreateProgram;
  final VoidCallback onSignOut;

  @override
  Widget build(BuildContext context) {
    final pages = [
      _OverviewPage(profile: profile, program: program, onOpenTraining: () => onTabChanged(1)),
      _TrainingPage(program: program, loading: loading, onCreateProgram: onCreateProgram),
      _ProfilePage(user: user, profile: profile, onSignOut: onSignOut),
    ];
    return Scaffold(
      appBar: AppBar(
        title: const _Brand(compact: true),
        actions: [
          if (loading)
            const Padding(padding: EdgeInsets.all(16), child: SizedBox.square(dimension: 18, child: CircularProgressIndicator(strokeWidth: 2)))
          else
            IconButton(tooltip: 'Обновить', onPressed: onRefresh, icon: const Icon(Icons.refresh)),
          const SizedBox(width: 4),
        ],
      ),
      body: SafeArea(
        top: false,
        child: Column(
          children: [
            if (error != null) Padding(padding: const EdgeInsets.fromLTRB(16, 4, 16, 8), child: _ErrorBanner(message: error!)),
            Expanded(child: IndexedStack(index: selectedTab, children: pages)),
          ],
        ),
      ),
      bottomNavigationBar: NavigationBar(
        selectedIndex: selectedTab,
        onDestinationSelected: onTabChanged,
        destinations: const [
          NavigationDestination(icon: Icon(Icons.home_outlined), selectedIcon: Icon(Icons.home), label: 'Обзор'),
          NavigationDestination(icon: Icon(Icons.fitness_center_outlined), selectedIcon: Icon(Icons.fitness_center), label: 'Тренировки'),
          NavigationDestination(icon: Icon(Icons.person_outline), selectedIcon: Icon(Icons.person), label: 'Профиль'),
        ],
      ),
    );
  }
}

class _OverviewPage extends StatelessWidget {
  const _OverviewPage({required this.profile, required this.program, required this.onOpenTraining});

  final ClientProfile profile;
  final ClientProgram? program;
  final VoidCallback onOpenTraining;

  @override
  Widget build(BuildContext context) {
    return ListView(
      padding: const EdgeInsets.fromLTRB(16, 8, 16, 24),
      children: [
        Container(
          padding: const EdgeInsets.all(22),
          decoration: BoxDecoration(
            color: _lime,
            borderRadius: BorderRadius.circular(20),
          ),
          child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
            const Text('ТВОЙ ПЛАН НА СЕГОДНЯ', style: TextStyle(fontSize: 10, letterSpacing: 1.2, fontWeight: FontWeight.w800, color: Color(0xFF53652D))),
            const SizedBox(height: 12),
            Text(_firstName(profile.fullName), style: const TextStyle(fontSize: 28, fontWeight: FontWeight.w800, letterSpacing: -.7)),
            const SizedBox(height: 4),
            Text('${_goalName(profile.goal)} · ${profile.daysPerWeek} трен. в неделю', style: const TextStyle(fontSize: 14, color: Color(0xFF4D5840))),
            const SizedBox(height: 18),
            OutlinedButton.icon(
              onPressed: onOpenTraining,
              icon: const Icon(Icons.arrow_forward),
              label: const Text('Открыть тренировки'),
              style: OutlinedButton.styleFrom(
                foregroundColor: _ink,
                side: const BorderSide(color: Color(0x55333D24)),
                minimumSize: const Size(0, 46),
                padding: const EdgeInsets.symmetric(horizontal: 16),
              ),
            ),
          ]),
        ),
        const SizedBox(height: 18),
        const _SectionTitle('Твоя программа'),
        const SizedBox(height: 10),
        Card(
          child: Padding(
            padding: const EdgeInsets.all(17),
            child: Row(children: [
              Container(width: 44, height: 44, decoration: BoxDecoration(color: const Color(0xFFF0F5E3), borderRadius: BorderRadius.circular(13)), child: const Icon(Icons.calendar_month_outlined, color: Color(0xFF79952F))),
              const SizedBox(width: 13),
              Expanded(child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                Text(program?.name ?? 'Программа ещё не создана', style: const TextStyle(fontWeight: FontWeight.w700, fontSize: 14)),
                const SizedBox(height: 4),
                Text(program == null ? 'Открой раздел тренировок, чтобы начать.' : '${program!.workoutDays.length} тренировок в расписании', style: const TextStyle(color: _muted, fontSize: 12)),
              ])),
            ]),
          ),
        ),
        const SizedBox(height: 14),
        Row(children: [
          Expanded(child: _MetricCard(label: 'Вес', value: profile.weightKg == null ? '—' : '${_number(profile.weightKg!)} кг', icon: Icons.monitor_weight_outlined)),
          const SizedBox(width: 10),
          Expanded(child: _MetricCard(label: 'Рост', value: '${profile.heightCm} см', icon: Icons.height)),
        ]),
      ],
    );
  }
}

class _TrainingPage extends StatelessWidget {
  const _TrainingPage({required this.program, required this.loading, required this.onCreateProgram});

  final ClientProgram? program;
  final bool loading;
  final Future<void> Function() onCreateProgram;

  @override
  Widget build(BuildContext context) {
    if (program == null) {
      return ListView(padding: const EdgeInsets.all(16), children: [
        const _SectionTitle('Тренировки'),
        const SizedBox(height: 12),
        Card(child: Padding(padding: const EdgeInsets.all(20), child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
          const Icon(Icons.fitness_center, size: 30, color: Color(0xFF7D9935)),
          const SizedBox(height: 12),
          const Text('Создай свою программу', style: TextStyle(fontWeight: FontWeight.w800, fontSize: 18)),
          const SizedBox(height: 7),
          const Text('GymAI подберёт тренировки и рассчитает ориентир по питанию на основе профиля и последнего замера веса.', style: TextStyle(color: _muted, height: 1.45)),
          const SizedBox(height: 16),
          FilledButton(onPressed: loading ? null : onCreateProgram, child: const Text('Создать программу')),
        ]))),
      ]);
    }

    final meal = program!.latestMealPlan;
    return ListView(
      padding: const EdgeInsets.fromLTRB(16, 8, 16, 24),
      children: [
        const _SectionTitle('Тренировки'),
        const SizedBox(height: 4),
        Text(program!.name, style: const TextStyle(color: _muted, fontSize: 13)),
        const SizedBox(height: 12),
        ...program!.workoutDays.map((day) => _WorkoutCard(day: day)),
        if (meal != null) ...[
          const SizedBox(height: 18),
          const _SectionTitle('Питание на день'),
          const SizedBox(height: 10),
          Card(child: Padding(padding: const EdgeInsets.all(16), child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
            Row(children: [
              Expanded(child: Text('${meal.calories} ккал', style: const TextStyle(fontSize: 21, fontWeight: FontWeight.w800))),
              const Icon(Icons.restaurant_menu, color: Color(0xFF829E34)),
            ]),
            const SizedBox(height: 12),
            Row(children: [
              Expanded(child: _Macro(label: 'Белки', value: meal.protein)),
              Expanded(child: _Macro(label: 'Жиры', value: meal.fat)),
              Expanded(child: _Macro(label: 'Углеводы', value: meal.carbs)),
            ]),
            if (meal.menu.isNotEmpty) ...[
              const Divider(height: 24),
              Text(meal.menu, style: const TextStyle(color: _muted, fontSize: 13, height: 1.5)),
            ],
          ]))),
        ],
      ],
    );
  }
}

class _WorkoutCard extends StatelessWidget {
  const _WorkoutCard({required this.day});

  final WorkoutDay day;

  @override
  Widget build(BuildContext context) {
    return Card(
      margin: const EdgeInsets.only(bottom: 9),
      child: ExpansionTile(
        tilePadding: const EdgeInsets.symmetric(horizontal: 15, vertical: 3),
        childrenPadding: const EdgeInsets.fromLTRB(15, 0, 15, 12),
        leading: Container(width: 38, height: 38, alignment: Alignment.center, decoration: BoxDecoration(color: const Color(0xFFF0F5E3), borderRadius: BorderRadius.circular(12)), child: Text('${day.dayOfWeek}', style: const TextStyle(fontWeight: FontWeight.w800, color: Color(0xFF718D2D)))),
        title: Text(day.title, style: const TextStyle(fontWeight: FontWeight.w700, fontSize: 14)),
        subtitle: Text('${day.items.length} упражнений', style: const TextStyle(fontSize: 12, color: _muted)),
        children: day.items.map((item) => Padding(
          padding: const EdgeInsets.only(top: 7),
          child: Row(crossAxisAlignment: CrossAxisAlignment.start, children: [
            const Padding(padding: EdgeInsets.only(top: 2), child: Icon(Icons.check_circle_outline, size: 17, color: Color(0xFF86A239))),
            const SizedBox(width: 9),
            Expanded(child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
              Text(item.name, style: const TextStyle(fontSize: 13, fontWeight: FontWeight.w600)),
              if (item.description.isNotEmpty) Padding(padding: const EdgeInsets.only(top: 3), child: Text(item.description, style: const TextStyle(color: _muted, fontSize: 12, height: 1.35))),
            ])),
            const SizedBox(width: 8),
            Text('${item.sets} × ${item.repetitions}', style: const TextStyle(fontWeight: FontWeight.w700, fontSize: 12)),
          ]),
        )).toList(),
      ),
    );
  }
}

class _ProfilePage extends StatelessWidget {
  const _ProfilePage({required this.user, required this.profile, required this.onSignOut});

  final SessionUser user;
  final ClientProfile profile;
  final VoidCallback onSignOut;

  @override
  Widget build(BuildContext context) {
    return ListView(padding: const EdgeInsets.fromLTRB(16, 8, 16, 24), children: [
      const _SectionTitle('Профиль'),
      const SizedBox(height: 12),
      Card(child: Padding(padding: const EdgeInsets.all(18), child: Column(children: [
        CircleAvatar(radius: 34, backgroundColor: _lime, foregroundColor: _ink, child: Text(_firstName(profile.fullName).substring(0, 1).toUpperCase(), style: const TextStyle(fontWeight: FontWeight.w800, fontSize: 24))),
        const SizedBox(height: 10),
        Text(profile.fullName, textAlign: TextAlign.center, style: const TextStyle(fontWeight: FontWeight.w800, fontSize: 18)),
        const SizedBox(height: 4),
        Text(user.email, style: const TextStyle(color: _muted, fontSize: 13)),
      ]))),
      const SizedBox(height: 12),
      Card(child: Column(children: [
        _ProfileRow(label: 'Цель', value: _goalName(profile.goal)),
        const Divider(height: 1, indent: 16, endIndent: 16),
        _ProfileRow(label: 'Уровень', value: _levelName(profile.level)),
        const Divider(height: 1, indent: 16, endIndent: 16),
        _ProfileRow(label: 'Тренировок в неделю', value: '${profile.daysPerWeek}'),
      ])),
      const SizedBox(height: 16),
      OutlinedButton.icon(
        onPressed: onSignOut,
        icon: const Icon(Icons.logout),
        label: const Text('Выйти из аккаунта'),
        style: OutlinedButton.styleFrom(minimumSize: const Size.fromHeight(48), foregroundColor: const Color(0xFF8E4D3E)),
      ),
    ]);
  }
}

class _Brand extends StatelessWidget {
  const _Brand({this.compact = false});

  final bool compact;

  @override
  Widget build(BuildContext context) {
    return Row(mainAxisSize: MainAxisSize.min, children: [
      Container(width: compact ? 34 : 42, height: compact ? 34 : 42, alignment: Alignment.center, decoration: BoxDecoration(color: _lime, borderRadius: BorderRadius.circular(12)), child: const Text('G', style: TextStyle(fontWeight: FontWeight.w900, fontSize: 19))),
      const SizedBox(width: 9),
      const Text('GYM', style: TextStyle(fontWeight: FontWeight.w900, letterSpacing: 1.2)),
      const Text('AI', style: TextStyle(fontWeight: FontWeight.w900, letterSpacing: 1.2, color: Color(0xFF89A83B))),
    ]);
  }
}

class _SectionTitle extends StatelessWidget {
  const _SectionTitle(this.title);

  final String title;

  @override
  Widget build(BuildContext context) => Text(title, style: const TextStyle(fontSize: 18, fontWeight: FontWeight.w800, letterSpacing: -.3));
}

class _MetricCard extends StatelessWidget {
  const _MetricCard({required this.label, required this.value, required this.icon});

  final String label;
  final String value;
  final IconData icon;

  @override
  Widget build(BuildContext context) => Card(child: Padding(padding: const EdgeInsets.all(14), child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
        Icon(icon, size: 19, color: const Color(0xFF789526)),
        const SizedBox(height: 9),
        Text(value, style: const TextStyle(fontWeight: FontWeight.w800, fontSize: 16)),
        const SizedBox(height: 2),
        Text(label, style: const TextStyle(color: _muted, fontSize: 12)),
      ])));
}

class _Macro extends StatelessWidget {
  const _Macro({required this.label, required this.value});

  final String label;
  final double value;

  @override
  Widget build(BuildContext context) => Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
        Text('${_number(value)} г', style: const TextStyle(fontWeight: FontWeight.w800, fontSize: 14)),
        Text(label, style: const TextStyle(color: _muted, fontSize: 11)),
      ]);
}

class _ProfileRow extends StatelessWidget {
  const _ProfileRow({required this.label, required this.value});

  final String label;
  final String value;

  @override
  Widget build(BuildContext context) => Padding(padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 15), child: Row(children: [
        Expanded(child: Text(label, style: const TextStyle(color: _muted, fontSize: 13))),
        const SizedBox(width: 12),
        Flexible(child: Text(value, textAlign: TextAlign.right, style: const TextStyle(fontWeight: FontWeight.w700, fontSize: 13))),
      ]));
}

class _ErrorBanner extends StatelessWidget {
  const _ErrorBanner({required this.message});

  final String message;

  @override
  Widget build(BuildContext context) => Container(
        padding: const EdgeInsets.all(12),
        decoration: BoxDecoration(color: const Color(0xFFFFF1ED), borderRadius: BorderRadius.circular(12), border: Border.all(color: const Color(0xFFF1D4CB))),
        child: Row(crossAxisAlignment: CrossAxisAlignment.start, children: [
          const Icon(Icons.error_outline, color: Color(0xFFA94737), size: 19),
          const SizedBox(width: 9),
          Expanded(child: Text(message, style: const TextStyle(color: Color(0xFF8B4638), fontSize: 12, height: 1.4))),
        ]),
      );
}

String _firstName(String fullName) {
  final parts = fullName.trim().split(RegExp(r'\s+'));
  return parts.isEmpty || parts.first.isEmpty ? 'Участник' : parts.first;
}

String _goalName(String value) => switch (value) {
      'weight_loss' => 'Снижение веса',
      'muscle_gain' => 'Набор мышц',
      'endurance' => 'Выносливость',
      _ => 'Поддержание формы',
    };

String _levelName(String value) => switch (value) {
      'beginner' => 'Начинающий',
      'intermediate' => 'Средний',
      'advanced' => 'Продвинутый',
      _ => value,
    };

String _number(double value) => value == value.roundToDouble() ? value.toStringAsFixed(0) : value.toStringAsFixed(1);
