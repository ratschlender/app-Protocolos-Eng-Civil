import { useEffect } from "react";
import { View, ActivityIndicator } from "react-native";
import { useRouter } from "expo-router";
import { getStoredUser } from "@/src/api";
import { colors } from "@/src/theme";

export default function Index() {
  const router = useRouter();
  useEffect(() => {
    (async () => {
      const u = await getStoredUser();
      if (u) router.replace("/(tabs)");
      else router.replace("/(auth)/login");
    })();
  }, []);
  return (
    <View style={{ flex: 1, backgroundColor: colors.surface, alignItems: "center", justifyContent: "center" }}>
      <ActivityIndicator color={colors.brand} />
    </View>
  );
}
