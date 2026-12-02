import { useEffect, useState } from 'react';
import {
  View,
  Text,
  Pressable,
  StyleSheet,
  Linking,
  ActivityIndicator,
  ScrollView,
  Alert,
} from 'react-native';
import { useLocalSearchParams, useRouter } from 'expo-router';
import { SafeAreaView } from 'react-native-safe-area-context';

import {
  Colors,
  FontSize,
  Radius,
  Spacing,
  UnknownVerdictStyle,
  VerdictStyles,
} from '../theme/appTheme';

// Replace 10.0.0.136 with your computer's LAN IPv4 address (see README).
const CHECK_URL_ENDPOINT = 'http://10.0.0.136:5000/checkurl';

// The LLM can take a while on a laptop; give up after this long.
const REQUEST_TIMEOUT_MS = 120_000;

type ForestResult = {
  prediction: string;
  confidence: number;
};

type CheckResult = {
  verdict: string;
  verdict_source: 'llm' | 'random_forest';
  llm_response: string | null;
  llm_error: string | null;
  random_forests: ForestResult[];
};

type CheckState =
  | { status: 'checking' }
  | { status: 'done'; result: CheckResult }
  | { status: 'error'; message: string }
  | { status: 'not-a-link' };

function isWebLink(value: string | undefined): value is string {
  if (!value) return false;
  try {
    const { protocol } = new URL(value);
    return protocol === 'http:' || protocol === 'https:';
  } catch {
    return false;
  }
}

function capitalize(word: string) {
  return word.charAt(0).toUpperCase() + word.slice(1);
}

export default function ResultScreen() {
  const router = useRouter();

  const { url } = useLocalSearchParams<{ url: string }>();

  const [check, setCheck] = useState<CheckState>({ status: 'checking' });
  const [showMoreInfo, setShowMoreInfo] = useState(false);

  // Send the scanned URL to the backend as soon as the screen opens.
  useEffect(() => {
    if (!isWebLink(url)) {
      setCheck({ status: 'not-a-link' });
      return;
    }

    const controller = new AbortController();
    const timeout = setTimeout(() => controller.abort(), REQUEST_TIMEOUT_MS);
    let cancelled = false;

    async function checkUrl() {
      setCheck({ status: 'checking' });
      setShowMoreInfo(false);
      try {
        const response = await fetch(CHECK_URL_ENDPOINT, {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ url }),
          signal: controller.signal,
        });
        const body = await response.json();
        if (cancelled) return;

        if (!response.ok) {
          setCheck({ status: 'error', message: body.error ?? `Server error (${response.status}).` });
          return;
        }
        setCheck({ status: 'done', result: body as CheckResult });
      } catch (error) {
        if (cancelled) return;
        console.error('Request failed:', error);
        setCheck({
          status: 'error',
          message: controller.signal.aborted
            ? 'The check took too long. Please try again.'
            : 'Could not reach the server. Is the backend running?',
        });
      } finally {
        clearTimeout(timeout);
      }
    }

    checkUrl();

    // Leaving the screen cancels the request.
    return () => {
      cancelled = true;
      clearTimeout(timeout);
      controller.abort();
    };
  }, [url]);

  function openUrl() {
    Linking.openURL(url).catch(() => Alert.alert('Could not open this link.'));
  }

  function openLink() {
    if (!isWebLink(url)) {
      Alert.alert('Only http and https links can be opened.');
      return;
    }

    if (check.status === 'done' && check.result.verdict === 'benign') {
      openUrl();
      return;
    }

    // Not verified as safe (malicious verdict, still checking, or check failed).
    const reason =
      check.status === 'done'
        ? `This link was classified as ${check.result.verdict}.`
        : 'This link has not been verified as safe.';
    Alert.alert('Open this link?', `${reason} Do you still want to open it?`, [
      { text: 'Cancel', style: 'cancel' },
      { text: 'Open anyway', style: 'destructive', onPress: openUrl },
    ]);
  }

  const verdictStyle =
    check.status === 'done'
      ? VerdictStyles[check.result.verdict] ?? UnknownVerdictStyle
      : UnknownVerdictStyle;

  return (
    <SafeAreaView style={styles.screen}>
      <View style={styles.header}>
        <Pressable
          style={({ pressed }) => [styles.closeButton, pressed && styles.closeButtonPressed]}
          onPress={() => router.replace('/')}
          accessibilityLabel="Back to home"
        >
          <Text style={styles.closeText}>✕</Text>
        </Pressable>
        <Text style={styles.headerTitle}>Scan Result</Text>
        <View style={styles.closeButton} />
      </View>

      <ScrollView contentContainerStyle={styles.content}>
        {/* Verdict */}
        <View style={styles.card}>
          {check.status === 'checking' && (
            <View style={styles.verdictBlock}>
              <View style={[styles.badge, { backgroundColor: Colors.primarySoft }]}>
                <ActivityIndicator color={Colors.primary} />
              </View>
              <Text style={styles.statusTitle}>Checking link...</Text>
              <Text style={styles.statusText}>This can take up to a minute.</Text>
            </View>
          )}

          {check.status === 'not-a-link' && (
            <View style={styles.verdictBlock}>
              <View style={[styles.badge, { backgroundColor: UnknownVerdictStyle.background }]}>
                <Text style={[styles.badgeSymbol, { color: UnknownVerdictStyle.color }]}>?</Text>
              </View>
              <Text style={styles.statusTitle}>Not a web link</Text>
              <Text style={styles.statusText}>
                This QR code doesn't contain a link, so there is nothing to check.
              </Text>
            </View>
          )}

          {check.status === 'error' && (
            <View style={styles.verdictBlock}>
              <View style={[styles.badge, { backgroundColor: Colors.dangerSoft }]}>
                <Text style={[styles.badgeSymbol, { color: Colors.danger }]}>!</Text>
              </View>
              <Text style={styles.statusTitle}>Check failed</Text>
              <Text style={styles.statusText}>{check.message}</Text>
            </View>
          )}

          {check.status === 'done' && (
            <>
              <View style={styles.verdictBlock}>
                <View style={[styles.badge, { backgroundColor: verdictStyle.background }]}>
                  <Text style={[styles.badgeSymbol, { color: verdictStyle.color }]}>
                    {verdictStyle.symbol}
                  </Text>
                </View>
                <Text style={[styles.verdict, { color: verdictStyle.color }]}>
                  {capitalize(check.result.verdict)}
                </Text>
              </View>

              <Pressable
                style={({ pressed }) => [styles.moreInfoToggle, pressed && styles.moreInfoTogglePressed]}
                onPress={() => setShowMoreInfo(!showMoreInfo)}
              >
                <Text style={styles.moreInfoToggleText}>
                  {showMoreInfo ? 'Hide info  ▲' : 'Show more info  ▼'}
                </Text>
              </Pressable>

              {showMoreInfo && (
                <View style={styles.moreInfo}>
                  <Text style={styles.sectionLabel}>AI ANALYSIS</Text>
                  {check.result.llm_response ? (
                    <Text style={styles.moreInfoText}>{check.result.llm_response}</Text>
                  ) : (
                    <Text style={styles.statusText}>
                      The AI explanation is unavailable right now, so this verdict
                      comes from the random forest models alone.
                    </Text>
                  )}

                  <Text style={[styles.sectionLabel, styles.sectionSpacing]}>MODEL VOTES</Text>
                  {check.result.random_forests.map((forest, i) => (
                    <View key={i} style={styles.voteRow}>
                      <Text style={styles.voteName}>Random forest {i + 1}</Text>
                      <Text style={styles.voteValue}>
                        {capitalize(forest.prediction)} · {Math.round(forest.confidence * 100)}%
                      </Text>
                    </View>
                  ))}
                </View>
              )}
            </>
          )}
        </View>

        {/* Scanned link */}
        <View style={styles.card}>
          <Text style={styles.sectionLabel}>SCANNED LINK</Text>
          <Text style={styles.url} selectable numberOfLines={4}>
            {url}
          </Text>
        </View>
      </ScrollView>

      <View style={styles.actions}>
        <Pressable
          style={({ pressed }) => [styles.primaryButton, pressed && styles.primaryButtonPressed]}
          onPress={openLink}
        >
          <Text style={styles.primaryButtonText}>Open Link</Text>
        </Pressable>

        <Pressable
          style={({ pressed }) => [styles.secondaryButton, pressed && styles.secondaryButtonPressed]}
          onPress={() => router.replace('/Scanner')}
        >
          <Text style={styles.secondaryButtonText}>Scan Another</Text>
        </Pressable>
      </View>
    </SafeAreaView>
  );
}

const styles = StyleSheet.create({
  screen: {
    flex: 1,
    backgroundColor: Colors.background,
  },

  header: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'space-between',
    paddingHorizontal: Spacing.md,
    paddingVertical: Spacing.sm,
  },

  headerTitle: {
    fontSize: FontSize.PrimaryText,
    fontWeight: '700',
    color: Colors.text,
  },

  closeButton: {
    width: 40,
    height: 40,
    borderRadius: Radius.pill,
    alignItems: 'center',
    justifyContent: 'center',
  },

  closeButtonPressed: {
    backgroundColor: Colors.border,
  },

  closeText: {
    fontSize: 18,
    color: Colors.text,
  },

  content: {
    padding: Spacing.md,
    gap: Spacing.md,
  },

  card: {
    padding: Spacing.lg,
    borderRadius: Radius.lg,
    backgroundColor: Colors.surface,
    borderWidth: 1,
    borderColor: Colors.border,
  },

  verdictBlock: {
    alignItems: 'center',
    gap: Spacing.sm,
  },

  badge: {
    width: 72,
    height: 72,
    borderRadius: Radius.pill,
    alignItems: 'center',
    justifyContent: 'center',
    marginBottom: Spacing.xs,
  },

  badgeSymbol: {
    fontSize: 34,
    fontWeight: '800',
  },

  verdict: {
    fontSize: FontSize.PrimaryHeading,
    fontWeight: '800',
  },

  statusTitle: {
    fontSize: FontSize.SecondaryHeading,
    fontWeight: '700',
    color: Colors.text,
  },

  statusText: {
    fontSize: FontSize.SecondaryText,
    color: Colors.textMuted,
    textAlign: 'center',
    lineHeight: 20,
  },

  moreInfoToggle: {
    alignSelf: 'center',
    marginTop: Spacing.md,
    paddingHorizontal: Spacing.md,
    paddingVertical: Spacing.sm,
    borderRadius: Radius.pill,
    backgroundColor: Colors.primarySoft,
  },

  moreInfoTogglePressed: {
    opacity: 0.7,
  },

  moreInfoToggleText: {
    color: Colors.primary,
    fontSize: FontSize.SecondaryText,
    fontWeight: '600',
  },

  moreInfo: {
    marginTop: Spacing.lg,
    paddingTop: Spacing.lg,
    borderTopWidth: 1,
    borderTopColor: Colors.border,
    gap: Spacing.sm,
  },

  sectionLabel: {
    fontSize: FontSize.Caption,
    fontWeight: '700',
    color: Colors.textMuted,
    letterSpacing: 0.8,
  },

  sectionSpacing: {
    marginTop: Spacing.md,
  },

  moreInfoText: {
    fontSize: FontSize.SecondaryText,
    color: Colors.text,
    lineHeight: 21,
  },

  voteRow: {
    flexDirection: 'row',
    justifyContent: 'space-between',
  },

  voteName: {
    fontSize: FontSize.SecondaryText,
    color: Colors.textMuted,
  },

  voteValue: {
    fontSize: FontSize.SecondaryText,
    fontWeight: '600',
    color: Colors.text,
  },

  url: {
    marginTop: Spacing.sm,
    fontSize: FontSize.SecondaryText,
    color: Colors.text,
    lineHeight: 20,
  },

  actions: {
    padding: Spacing.md,
    gap: Spacing.sm,
    borderTopWidth: 1,
    borderTopColor: Colors.border,
    backgroundColor: Colors.surface,
  },

  primaryButton: {
    backgroundColor: Colors.primary,
    paddingVertical: 16,
    borderRadius: Radius.md,
    alignItems: 'center',
  },

  primaryButtonPressed: {
    backgroundColor: Colors.primaryPressed,
  },

  primaryButtonText: {
    color: Colors.textOnPrimary,
    fontSize: FontSize.PrimaryText,
    fontWeight: '700',
  },

  secondaryButton: {
    paddingVertical: 16,
    borderRadius: Radius.md,
    alignItems: 'center',
    backgroundColor: Colors.primarySoft,
  },

  secondaryButtonPressed: {
    opacity: 0.7,
  },

  secondaryButtonText: {
    color: Colors.primary,
    fontSize: FontSize.PrimaryText,
    fontWeight: '700',
  },
});
