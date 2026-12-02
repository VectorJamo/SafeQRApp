import { View, StyleSheet } from 'react-native';

// A simple QR-code logo (three finder squares + a few modules) built from
// Views, so the app needs no image or icon library for it.
export default function QrGlyph({ size = 72, color = '#0A6CF5' }: { size?: number; color?: string }) {
  const unit = size / 7;

  const finder = (top: number, left: number) => (
    <View
      style={[
        styles.abs,
        {
          top: top * unit,
          left: left * unit,
          width: unit * 3,
          height: unit * 3,
          borderWidth: unit * 0.75,
          borderColor: color,
          borderRadius: unit * 0.6,
          alignItems: 'center',
          justifyContent: 'center',
        },
      ]}
    >
      <View style={{ width: unit, height: unit, backgroundColor: color, borderRadius: unit * 0.25 }} />
    </View>
  );

  const dot = (top: number, left: number) => (
    <View
      key={`${top}-${left}`}
      style={[
        styles.abs,
        {
          top: top * unit,
          left: left * unit,
          width: unit,
          height: unit,
          backgroundColor: color,
          borderRadius: unit * 0.25,
        },
      ]}
    />
  );

  return (
    <View style={{ width: size, height: size }}>
      {finder(0, 0)}
      {finder(0, 4)}
      {finder(4, 0)}
      {[
        [4, 4], [4, 6], [5, 5], [6, 4], [6, 6], [3.5, 3], [3, 5.5],
      ].map(([t, l]) => dot(t, l))}
    </View>
  );
}

const styles = StyleSheet.create({
  abs: { position: 'absolute' },
});
