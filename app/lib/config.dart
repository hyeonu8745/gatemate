// 기기 주소. 실행할 때 바꿀 수 있다.
//   flutter run --dart-define=SENSOR_URL=http://192.168.0.122:5000 --dart-define=GATE_URL=http://192.168.0.200
const sensorUrl = String.fromEnvironment(
  'SENSOR_URL',
  defaultValue: 'http://192.168.0.122:5000',
);
const gateUrl = String.fromEnvironment(
  'GATE_URL',
  defaultValue: 'http://192.168.0.200',
);
