import { createTheme } from '@mui/material/styles';
import tokens from './tokens';

/** MUI 仅作组件底座，视觉由 Design Token 全量覆盖。 */
const muiTheme = createTheme({
  palette: {
    mode: 'dark',
    primary: { main: tokens.accent, contrastText: tokens.bg },
    secondary: { main: tokens.text2 },
    error: { main: tokens.danger },
    warning: { main: tokens.warn },
    success: { main: tokens.ok },
    background: { default: tokens.bg, paper: tokens.surface },
    text: { primary: tokens.text, secondary: tokens.text2, disabled: tokens.text3 },
    divider: tokens.line,
  },
  typography: {
    fontFamily: tokens.sans,
    fontSize: 14,
    h1: { fontFamily: tokens.serif, fontWeight: 500, fontSize: '2rem' },
    h2: { fontFamily: tokens.serif, fontWeight: 500, fontSize: '1.5rem' },
    h3: { fontFamily: tokens.serif, fontWeight: 500, fontSize: '1.2rem' },
    button: { textTransform: 'none', fontWeight: 500 },
    body1: { color: tokens.text },
    body2: { color: tokens.text2 },
    caption: { color: tokens.text3 },
  },
  shape: { borderRadius: 5 },
  components: {
    MuiCssBaseline: {
      styleOverrides: {
        body: { backgroundColor: tokens.bg, color: tokens.text },
      },
    },
    MuiPaper: {
      styleOverrides: {
        root: {
          backgroundImage: 'none',
          backgroundColor: tokens.surface,
          border: `1px solid ${tokens.line}`,
          borderRadius: tokens.radius,
        },
      },
    },
    MuiButton: {
      defaultProps: { disableElevation: true },
      styleOverrides: {
        root: {
          borderRadius: tokens.radius,
          minHeight: 32,
          paddingInline: 14,
          border: `1px solid ${tokens.line}`,
          color: tokens.text,
          '&:hover': { borderColor: 'rgba(200,164,92,.45)', backgroundColor: 'rgba(200,164,92,.08)' },
        },
        containedPrimary: {
          backgroundColor: tokens.accent,
          color: tokens.bg,
          borderColor: tokens.accent,
          '&:hover': { backgroundColor: '#D6B46C' },
        },
      },
    },
    MuiTextField: {
      defaultProps: { size: 'small' },
    },
    MuiOutlinedInput: {
      styleOverrides: {
        root: {
          borderRadius: tokens.radius,
          backgroundColor: tokens.surface2,
          color: tokens.text,
          '& fieldset': { borderColor: tokens.line },
          '&:hover fieldset': { borderColor: 'rgba(200,164,92,.35)' },
          '&.Mui-focused fieldset': { borderColor: tokens.accent },
        },
        input: { color: tokens.text },
      },
    },
    MuiInputLabel: {
      styleOverrides: { root: { color: tokens.text2 } },
    },
    MuiSelect: {
      styleOverrides: { root: { backgroundColor: tokens.surface2, borderRadius: tokens.radius } },
    },
    MuiDialog: {
      styleOverrides: { paper: { backgroundColor: tokens.surface, border: `1px solid ${tokens.line}` } },
    },
    MuiDialogTitle: {
      styleOverrides: { root: { fontFamily: tokens.serif, fontWeight: 500, padding: '20px 24px 8px' } },
    },
    MuiDialogContent: {
      styleOverrides: { root: { padding: '8px 24px 20px' } },
    },
    MuiDialogActions: {
      styleOverrides: { root: { padding: '12px 24px 20px', gap: 8 } },
    },
    MuiTooltip: {
      styleOverrides: {
        tooltip: {
          backgroundColor: tokens.surface2,
          border: `1px solid ${tokens.line}`,
          color: tokens.text,
          borderRadius: tokens.radius,
          fontSize: 12,
        },
      },
    },
    MuiSnackbarContent: {
      styleOverrides: {
        root: { backgroundColor: tokens.surface2, color: tokens.text, border: `1px solid ${tokens.line}` },
      },
    },
    MuiChip: {
      styleOverrides: { root: { borderRadius: tokens.radius } },
    },
    MuiTab: {
      styleOverrides: { root: { textTransform: 'none', minHeight: 36 } },
    },
  },
});

export default muiTheme;
