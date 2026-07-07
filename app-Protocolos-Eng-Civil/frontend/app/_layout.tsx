import { Stack } from "expo-router";
import * as SplashScreen from "expo-splash-screen";
import { useEffect, useState } from "react";
import { LogBox, View, ActivityIndicator } from "react-native";
import { SafeAreaProvider } from "react-native-safe-area-context";
import { GestureHandlerRootView } from "react-native-gesture-handler";
import { StatusBar } from "expo-status-bar";

import { useIconFonts } from "@/src/hooks/use-icon-fonts";
import { api } from "@/src/api";
import { colors } from "@/src/theme";

LogBox.ignoreAllLogs(true);
SplashScreen.preventAutoHideAsync();

export default function RootLayout() {
  const [loaded, error] = useIconFonts();
  const [seeded, setSeeded] = useState(false);

  useEffect(() => {
    // Fire-and-forget seed (idempotent)
    api("/seed", { method: "POST", auth: false })
      .catch(() => {})
      .finally(() => setSeeded(true));
  }, []);

  useEffect(() => {
    if ((loaded || error) && seeded) {
      SplashScreen.hideAsync();
    }
  }, [loaded, error, seeded]);

  if ((!loaded && !error) || !seeded) {
    return (
      <View style={{ flex: 1, backgroundColor: colors.surfaceInverse, alignItems: "center", justifyContent: "center" }}>
        <ActivityIndicator color={colors.brand} />
      </View>
    );
  }

  return (
    <GestureHandlerRootView style={{ flex: 1 }}>
      <SafeAreaProvider>
        <StatusBar style="dark" />
        <Stack screenOptions={{ headerShown: false, contentStyle: { backgroundColor: colors.surface } }} />
      </SafeAreaProvider>
    </GestureHandlerRootView>
  );
}
