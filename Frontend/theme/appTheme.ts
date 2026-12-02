// Shared look for every screen: change a value here and it changes app-wide.

export const Colors = {
  primary: '#0A6CF5',
  primaryPressed: '#0857C6',
  primarySoft: '#E7F0FE',

  background: '#F5F7FB',
  surface: '#FFFFFF',
  border: '#E3E8F0',

  text: '#0F172A',
  textMuted: '#64748B',
  textOnPrimary: '#FFFFFF',

  danger: '#D93025',
  dangerSoft: '#FDECEA',
  warning: '#C26A00',
  warningSoft: '#FFF3E0',
  success: '#1E8E3E',
  successSoft: '#E6F4EA',

  cameraOverlay: 'rgba(0, 0, 0, 0.6)',
  scanFrame: '#FFFFFF',
};

export const Spacing = {
  xs: 4,
  sm: 8,
  md: 16,
  lg: 24,
  xl: 32,
};

export const Radius = {
  sm: 8,
  md: 14,
  lg: 20,
  pill: 999,
};

export const FontSize: Record<string, number> = {
  PrimaryText: 16,
  SecondaryText: 14,
  Caption: 12,

  PrimaryHeading: 32,
  SecondaryHeading: 24,
};

// How each classifier verdict is shown on the result screen.
export const VerdictStyles: Record<string, { color: string; background: string; symbol: string }> = {
  benign: { color: Colors.success, background: Colors.successSoft, symbol: '✓' },
  phishing: { color: Colors.danger, background: Colors.dangerSoft, symbol: '!' },
  malware: { color: Colors.danger, background: Colors.dangerSoft, symbol: '!' },
  defacement: { color: Colors.warning, background: Colors.warningSoft, symbol: '!' },
};

export const UnknownVerdictStyle = { color: Colors.textMuted, background: Colors.border, symbol: '?' };
