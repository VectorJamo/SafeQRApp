import { View, Text, Pressable, StyleSheet } from 'react-native';
import { useRouter } from 'expo-router';
import { SafeAreaView } from 'react-native-safe-area-context';

import QrGlyph from '../components/QrGlyph';
import { Colors, FontSize, Radius, Spacing } from '../theme/appTheme';

const STEPS = [
  'Scan any QR code with your camera',
  'We check the link for phishing, malware and defacement',
  'Open it only if it looks safe',
];

export default function HomeScreen() {
  const router = useRouter();

  return (
    <SafeAreaView style={styles.container}>
      <Text style={styles.brand}>SafeQR</Text>

      <View style={styles.hero}>
        <View style={styles.logoTile}>
          <QrGlyph size={84} color={Colors.primary} />
        </View>

        <Text style={styles.title}>Scan with confidence</Text>
        <Text style={styles.subtitle}>
          Check where a QR code really leads before you open it.
        </Text>

        <View style={styles.steps}>
          {STEPS.map((step, i) => (
            <View key={step} style={styles.stepRow}>
              <View style={styles.stepNumber}>
                <Text style={styles.stepNumberText}>{i + 1}</Text>
              </View>
              <Text style={styles.stepText}>{step}</Text>
            </View>
          ))}
        </View>
      </View>

      <Pressable
        style={({ pressed }) => [styles.button, pressed && styles.buttonPressed]}
        onPress={() => router.push('/Scanner')}
      >
        <Text style={styles.buttonText}>Scan QR Code</Text>
      </Pressable>
    </SafeAreaView>
  );
}

const styles = StyleSheet.create({
  container: {
    flex: 1,
    backgroundColor: Colors.background,
    paddingHorizontal: Spacing.lg,
    paddingBottom: Spacing.lg,
  },

  brand: {
    fontSize: FontSize.PrimaryText,
    fontWeight: '800',
    color: Colors.primary,
    letterSpacing: 0.5,
    marginTop: Spacing.md,
  },

  hero: {
    flex: 1,
    justifyContent: 'center',
    alignItems: 'center',
    gap: Spacing.md,
  },

  logoTile: {
    padding: Spacing.lg,
    borderRadius: Radius.lg,
    backgroundColor: Colors.primarySoft,
    marginBottom: Spacing.sm,
  },

  title: {
    fontSize: FontSize.PrimaryHeading,
    fontWeight: '800',
    color: Colors.text,
    textAlign: 'center',
  },

  subtitle: {
    fontSize: FontSize.PrimaryText,
    color: Colors.textMuted,
    textAlign: 'center',
    lineHeight: 22,
  },

  steps: {
    alignSelf: 'stretch',
    marginTop: Spacing.md,
    padding: Spacing.md,
    gap: Spacing.md,
    borderRadius: Radius.md,
    backgroundColor: Colors.surface,
    borderWidth: 1,
    borderColor: Colors.border,
  },

  stepRow: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: Spacing.md,
  },

  stepNumber: {
    width: 28,
    height: 28,
    borderRadius: Radius.pill,
    backgroundColor: Colors.primarySoft,
    alignItems: 'center',
    justifyContent: 'center',
  },

  stepNumberText: {
    color: Colors.primary,
    fontWeight: '700',
  },

  stepText: {
    flex: 1,
    fontSize: FontSize.SecondaryText,
    color: Colors.text,
  },

  button: {
    backgroundColor: Colors.primary,
    paddingVertical: 18,
    borderRadius: Radius.md,
    alignItems: 'center',
  },

  buttonPressed: {
    backgroundColor: Colors.primaryPressed,
  },

  buttonText: {
    color: Colors.textOnPrimary,
    fontSize: FontSize.PrimaryText,
    fontWeight: '700',
  },
});
