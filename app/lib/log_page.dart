import 'package:flutter/material.dart';
import 'dart:convert';
import 'package:http/http.dart' as http;
import 'config.dart';
import 'log_detail_page.dart';

class LogEntry {
  final String time, msg, img;
  LogEntry(this.time, this.msg, this.img);

  factory LogEntry.fromJson(Map<String, dynamic> j) =>
      LogEntry(j['time'], j['message'], j['image_url']);
}

class LogPage extends StatefulWidget {
  const LogPage({super.key});
  @override
  State<LogPage> createState() => _LogPageState();
}

class _LogPageState extends State<LogPage> {
  List<LogEntry> logs = [];
  String status = '불러오는 중';

  @override
  void initState() {
    super.initState();
    _fetch();
  }

  Future<void> _fetch() async {
    try {
      final res = await http
          .get(Uri.parse('$sensorUrl/logs'))
          .timeout(const Duration(seconds: 5));
      if (!mounted) return;
      if (res.statusCode != 200) {
        setState(() => status = '불러오지 못했습니다 (${res.statusCode})');
        return;
      }
      final List list = jsonDecode(res.body);
      setState(() {
        logs = list.map((e) => LogEntry.fromJson(e)).toList();
        status = '아직 기록이 없습니다';
      });
    } catch (_) {
      if (mounted) setState(() => status = '센서부에 연결할 수 없습니다');
    }
  }

  @override
  Widget build(BuildContext context) => Scaffold(
        appBar: AppBar(title: const Text('로그 확인')),
        body: logs.isEmpty
            ? Center(child: Text(status))
            : ListView.builder(
                padding: const EdgeInsets.all(16),
                itemCount: logs.length,
                itemBuilder: (context, i) => _card(context, logs[i]),
              ),
      );

  Widget _card(BuildContext context, LogEntry entry) => Card(
        margin: const EdgeInsets.symmetric(vertical: 8),
        child: ListTile(
          leading: const Icon(Icons.history),
          title: Text('${entry.time} - ${entry.msg}'),
          trailing: entry.img.isEmpty
              ? null
              : ClipRRect(
                  borderRadius: BorderRadius.circular(8),
                  child: Image.network(
                    '$sensorUrl${entry.img}',
                    width: 80,
                    height: 60,
                    fit: BoxFit.cover,
                    errorBuilder: (_, __, ___) =>
                        const Icon(Icons.broken_image),
                  ),
                ),
          onTap: () => Navigator.push(
            context,
            MaterialPageRoute(builder: (_) => LogDetailPage(entry: entry)),
          ),
        ),
      );
}
