import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import { BrowserRouter } from "react-router-dom";
import { MantineProvider, createTheme } from "@mantine/core";
import "@mantine/core/styles.css";
import "./index.css";
import App from "./App.jsx";

const theme = createTheme({
  primaryColor: "violet",
  primaryShade: { light: 6, dark: 4 },
  defaultRadius: "lg",
  radius: {
    xs: "0.375rem",
    sm: "0.625rem",
    md: "0.875rem",
    lg: "1.125rem",
    xl: "1.5rem",
  },
  fontFamily:
    '"Avenir Next", Avenir, "Segoe UI", system-ui, -apple-system, sans-serif',
  headings: {
    fontFamily:
      '"Avenir Next", Avenir, "Segoe UI", system-ui, -apple-system, sans-serif',
    fontWeight: "800",
    sizes: {
      h1: { fontSize: "clamp(1.85rem, 4vw, 2.6rem)", lineHeight: "1.08" },
      h2: { fontSize: "clamp(1.45rem, 3vw, 2rem)", lineHeight: "1.12" },
      h3: { fontSize: "1.3rem", lineHeight: "1.2" },
      h4: { fontSize: "1.08rem", lineHeight: "1.25" },
      h5: { fontSize: "0.96rem", lineHeight: "1.3" },
      h6: { fontSize: "0.85rem", lineHeight: "1.35" },
    },
  },
  shadows: {
    xs: "0 1px 2px rgba(34, 27, 57, 0.08)",
    sm: "0 3px 9px rgba(34, 27, 57, 0.10), 0 1px 2px rgba(34, 27, 57, 0.08)",
    md: "0 8px 22px rgba(34, 27, 57, 0.12), 0 2px 5px rgba(34, 27, 57, 0.08)",
    lg: "0 18px 48px rgba(34, 27, 57, 0.16), 0 4px 12px rgba(34, 27, 57, 0.08)",
    xl: "0 28px 70px rgba(34, 27, 57, 0.20), 0 8px 20px rgba(34, 27, 57, 0.10)",
  },
  components: {
    Button: {
      defaultProps: {
        radius: "md",
      },
    },
    ActionIcon: {
      defaultProps: {
        radius: "md",
      },
    },
    Card: {
      defaultProps: {
        radius: "lg",
        shadow: "sm",
      },
    },
    Paper: {
      defaultProps: {
        radius: "lg",
        shadow: "sm",
      },
    },
    Drawer: {
      defaultProps: {
        radius: "lg",
      },
    },
    Badge: {
      defaultProps: {
        radius: "xl",
      },
    },
    TextInput: {
      defaultProps: {
        radius: "md",
      },
    },
    Textarea: {
      defaultProps: {
        radius: "md",
      },
    },
    Select: {
      defaultProps: {
        radius: "md",
      },
    },
  },
});

createRoot(document.getElementById("root")).render(
  <StrictMode>
    <MantineProvider theme={theme} defaultColorScheme="auto">
      <BrowserRouter>
        <App />
      </BrowserRouter>
    </MantineProvider>
  </StrictMode>
);
