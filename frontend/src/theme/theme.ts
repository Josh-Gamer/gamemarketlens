import { createTheme } from "@mui/material/styles";

export const appTheme = createTheme({
  cssVariables: {
    colorSchemeSelector: "class",
    cssVarPrefix: "gmi"
  },
  palette: {
    mode: "light",
    primary: {
      main: "#24535d",
      light: "#4f7e87",
      dark: "#173e47",
      contrastText: "#ffffff"
    },
    secondary: {
      main: "#8a5a2b",
      light: "#b9844f",
      dark: "#5c3818",
      contrastText: "#ffffff"
    },
    background: {
      default: "#edf1ef",
      paper: "#fffdf8"
    },
    text: {
      primary: "#172026",
      secondary: "#526168"
    },
    divider: "#cbd5d3",
    success: {
      main: "#397553",
      light: "#dcefe3",
      dark: "#1d4d34",
      contrastText: "#ffffff"
    },
    warning: {
      main: "#a36a16",
      light: "#fff1cf",
      dark: "#65440f",
      contrastText: "#172026"
    },
    error: {
      main: "#9b3b34",
      light: "#f8dddb",
      dark: "#68231e",
      contrastText: "#ffffff"
    },
    info: {
      main: "#37656f",
      light: "#e4eff1",
      dark: "#214851",
      contrastText: "#ffffff"
    },
    action: {
      focus: "rgb(36 83 93 / 28%)",
      selected: "rgb(36 83 93 / 10%)"
    }
  },
  typography: {
    fontFamily:
      'Inter, ui-sans-serif, system-ui, -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif',
    h1: {
      fontSize: "clamp(1.7rem, 3vw, 2.35rem)",
      fontWeight: 750,
      letterSpacing: "-0.025em",
      lineHeight: 1.12
    },
    h2: {
      fontSize: "1.3rem",
      fontWeight: 720,
      letterSpacing: "-0.012em",
      lineHeight: 1.25
    },
    h3: {
      fontSize: "1rem",
      fontWeight: 700,
      lineHeight: 1.35
    },
    body1: {
      lineHeight: 1.55
    },
    button: {
      fontWeight: 700,
      textTransform: "none"
    }
  },
  spacing: 8,
  shape: {
    borderRadius: 8
  },
  breakpoints: {
    values: {
      xs: 0,
      sm: 640,
      md: 980,
      lg: 1200,
      xl: 1440
    }
  },
  components: {
    MuiAlert: {
      defaultProps: {
        icon: false,
        variant: "outlined"
      }
    },
    MuiButton: {
      defaultProps: {
        disableElevation: true,
        variant: "outlined"
      }
    },
    MuiCard: {
      defaultProps: {
        variant: "outlined"
      }
    },
    MuiChip: {
      defaultProps: {
        size: "small",
        variant: "outlined"
      }
    },
    MuiDialog: {
      defaultProps: {
        fullWidth: true,
        maxWidth: "sm"
      }
    },
    MuiPaper: {
      defaultProps: {
        elevation: 0
      }
    },
    MuiTextField: {
      defaultProps: {
        fullWidth: true,
        size: "small",
        variant: "outlined"
      }
    },
  }
});
