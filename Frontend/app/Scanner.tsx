import { useState } from 'react';
import { View, Text, Pressable, StyleSheet } from 'react-native';
import { CameraView, useCameraPermissions } from 'expo-camera';
import { useRouter } from 'expo-router';
import { StatusBar } from 'expo-status-bar';
import { SafeAreaView, useSafeAreaInsets } from 'react-native-safe-area-context';

import QrGlyph from '../components/QrGlyph';
import { Colors, FontSize, Radius, Spacing } from '../theme/appTheme';

const FRAME_SIZE = 260;
const CORNER_SIZE = 36;
const CORNER_WIDTH = 5;

export default function ScannerScreen() {
  const router = useRouter();
  const insets = useSafeAreaInsets();

  const [permission, requestPermission] = useCameraPermissions();
  const [scanned, setScanned] = useState(false);

  if (!permission) {
    return <View style={styles.camera} />;
  }

  if (!permission.granted) {
    return (
      <SafeAreaView style={styles.permissionContainer}>
        <View style={styles.permissionTile}>
          <QrGlyph size={64} color={Colors.primary} />
        </View>

        <Text style={styles.permissionTitle}>Camera access needed</Text>
        <Text style={styles.permissionText}>
          SafeQR uses your camera only to read QR codes.
        </Text>

        <Pressable
          style={({ pressed }) => [styles.primaryButton, pressed && styles.primaryButtonPressed]}
          onPress={requestPermission}
        >
          <Text style={styles.primaryButtonText}>Allow Camera</Text>
        </Pressable>

        <Pressable onPress={() => router.back()}>
          <Text style={styles.linkText}>Not now</Text>
        </Pressable>
      </SafeAreaView>
    );
  }

  function handleBarcodeScanned({ data }: { data: string }) {
    if (scanned) return;

    setScanned(true);

    router.replace({
      pathname: '/Result',
      params: { url: data },
    });
  }

  return (
    <View style={styles.camera}>
      <StatusBar style="light" />

      <CameraView
        style={StyleSheet.absoluteFill}
        facing="back"
        barcodeScannerSettings={{
          barcodeTypes: ['qr'],
        }}
        onBarcodeScanned={scanned ? undefined : handleBarcodeScanned}
      />

      {/* Dimmed overlay with a clear square window in the middle. */}
      <View style={StyleSheet.absoluteFill}>
        <View style={[styles.dim, styles.top, { paddingTop: insets.top + Spacing.lg }]}>
          <Text style={styles.title}>Scan a QR code</Text>
          <Text style={styles.instruction}>Fit the code inside the frame</Text>
        </View>

        <View style={styles.middleRow}>
          <View style={styles.dim} />
          <View style={styles.frame}>
            <View style={[styles.corner, styles.topLeft]} />
            <View style={[styles.corner, styles.topRight]} />
            <View style={[styles.corner, styles.bottomLeft]} />
            <View style={[styles.corner, styles.bottomRight]} />
          </View>
          <View style={styles.dim} />
        </View>

        <View style={[styles.dim, styles.bottom, { paddingBottom: insets.bottom + Spacing.xl }]}>
          <Pressable
            style={({ pressed }) => [styles.cancelButton, pressed && styles.cancelButtonPressed]}
            onPress={() => router.back()}
          >
            <Text style={styles.cancelText}>Cancel</Text>
          </Pressable>
        </View>
      </View>
    </View>
  );
}

const styles = StyleSheet.create({
  camera: {
    flex: 1,
    backgroundColor: 'black',
  },

  dim: {
    flex: 1,
    backgroundColor: Colors.cameraOverlay,
  },

  top: {
    alignItems: 'center',
    justifyContent: 'flex-end',
    paddingBottom: Spacing.lg,
    gap: Spacing.xs,
  },

  middleRow: {
    flexDirection: 'row',
    height: FRAME_SIZE,
  },

  frame: {
    width: FRAME_SIZE,
    height: FRAME_SIZE,
  },

  bottom: {
    alignItems: 'center',
    justifyContent: 'flex-end',
  },

  title: {
    color: 'white',
    fontSize: FontSize.SecondaryHeading,
    fontWeight: '700',
  },

  instruction: {
    color: 'rgba(255, 255, 255, 0.8)',
    fontSize: FontSize.SecondaryText,
  },

  corner: {
    position: 'absolute',
    width: CORNER_SIZE,
    height: CORNER_SIZE,
    borderColor: Colors.scanFrame,
  },

  topLeft: {
    top: 0,
    left: 0,
    borderTopWidth: CORNER_WIDTH,
    borderLeftWidth: CORNER_WIDTH,
    borderTopLeftRadius: Radius.md,
  },

  topRight: {
    top: 0,
    right: 0,
    borderTopWidth: CORNER_WIDTH,
    borderRightWidth: CORNER_WIDTH,
    borderTopRightRadius: Radius.md,
  },

  bottomLeft: {
    bottom: 0,
    left: 0,
    borderBottomWidth: CORNER_WIDTH,
    borderLeftWidth: CORNER_WIDTH,
    borderBottomLeftRadius: Radius.md,
  },

  bottomRight: {
    bottom: 0,
    right: 0,
    borderBottomWidth: CORNER_WIDTH,
    borderRightWidth: CORNER_WIDTH,
    borderBottomRightRadius: Radius.md,
  },

  cancelButton: {
    paddingHorizontal: Spacing.xl,
    paddingVertical: 14,
    borderRadius: Radius.pill,
    backgroundColor: 'rgba(255, 255, 255, 0.18)',
  },

  cancelButtonPressed: {
    backgroundColor: 'rgba(255, 255, 255, 0.3)',
  },

  cancelText: {
    color: 'white',
    fontSize: FontSize.PrimaryText,
    fontWeight: '600',
  },

  permissionContainer: {
    flex: 1,
    justifyContent: 'center',
    alignItems: 'center',
    padding: Spacing.lg,
    gap: Spacing.md,
    backgroundColor: Colors.background,
  },

  permissionTile: {
    padding: Spacing.lg,
    borderRadius: Radius.lg,
    backgroundColor: Colors.primarySoft,
  },

  permissionTitle: {
    fontSize: FontSize.SecondaryHeading,
    fontWeight: '700',
    color: Colors.text,
  },

  permissionText: {
    fontSize: FontSize.PrimaryText,
    color: Colors.textMuted,
    textAlign: 'center',
    marginBottom: Spacing.sm,
  },

  primaryButton: {
    alignSelf: 'stretch',
    backgroundColor: Colors.primary,
    paddingVertical: 18,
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

  linkText: {
    color: Colors.primary,
    fontSize: FontSize.PrimaryText,
    padding: Spacing.sm,
  },
});
