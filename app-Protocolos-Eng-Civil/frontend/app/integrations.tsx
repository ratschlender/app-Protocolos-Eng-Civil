import { View, Text, StyleSheet, ScrollView, Pressable } from "react-native";
import { SafeAreaView } from "react-native-safe-area-context";
import { Ionicons } from "@expo/vector-icons";
import { useRouter } from "expo-router";
import { colors, spacing, fonts, fontSize } from "@/src/theme";

const INT = [
  { icon: "server", name: "ERP CONSTRUÇÃO", desc: "Sienge, Mega, TOTVS", status: "PLANEJADO" },
  { icon: "cube", name: "SISTEMAS BIM", desc: "Revit, ArchiCAD, Navisworks", status: "PLANEJADO" },
  { icon: "document", name: "PLANILHAS EXCEL", desc: "Importar/exportar CSV/XLSX", status: "PLANEJADO" },
  { icon: "logo-whatsapp", name: "WHATSAPP BUSINESS", desc: "Notificações + alertas em grupos", status: "PLANEJADO" },
  { icon: "logo-google", name: "GOOGLE DRIVE", desc: "Backup automático de fotos e RDOs", status: "PLANEJADO" },
  { icon: "briefcase", name: "MICROSOFT 365", desc: "SharePoint + Teams", status: "PLANEJADO" },
];

export default function Integrations() {
  const router = useRouter();
  return (
    <SafeAreaView style={styles.container} edges={["top", "bottom"]}>
      <View style={styles.header}>
        <Pressable onPress={() => router.back()} style={styles.back}><Ionicons name="arrow-back" size={22} color={colors.onSurface} /></Pressable>
        <View><Text style={styles.hLabel}>INTEGRAÇÕES</Text><Text style={styles.hTitle}>Ecossistema</Text></View>
      </View>

      <ScrollView contentContainerStyle={styles.scroll}>
        <View style={styles.info}>
          <Text style={styles.infoText}>A plataforma foi projetada para integrar com o ecossistema existente da construtora, evitando dupla digitação e mantendo dados sincronizados.</Text>
        </View>
        {INT.map((i, idx) => (
          <View key={idx} style={styles.card}>
            <View style={styles.iconBox}><Ionicons name={i.icon as any} size={24} color={colors.onSurface} /></View>
            <View style={{ flex: 1 }}>
              <Text style={styles.name}>{i.name}</Text>
              <Text style={styles.desc}>{i.desc}</Text>
            </View>
            <View style={styles.badge}><Text style={styles.badgeText}>{i.status}</Text></View>
          </View>
        ))}
      </ScrollView>
    </SafeAreaView>
  );
}

const styles = StyleSheet.create({
  container: { flex: 1, backgroundColor: colors.surface },
  header: { flexDirection: "row", alignItems: "center", gap: spacing.md, padding: spacing.lg, borderBottomWidth: 2, borderBottomColor: colors.borderStrong },
  back: { width: 40, height: 40, borderWidth: 2, borderColor: colors.borderStrong, alignItems: "center", justifyContent: "center" },
  hLabel: { fontFamily: fonts.mono, fontSize: fontSize.xs, letterSpacing: 1.5, color: colors.info, fontWeight: "700" },
  hTitle: { fontFamily: fonts.display, fontSize: fontSize.xl, fontWeight: "900", color: colors.onSurface, letterSpacing: -0.5, marginTop: 2 },
  scroll: { padding: spacing.lg, gap: spacing.md, paddingBottom: spacing["2xl"] },
  info: { borderWidth: 2, borderColor: colors.borderStrong, padding: spacing.md, backgroundColor: colors.surfaceSecondary },
  infoText: { fontFamily: fonts.mono, fontSize: fontSize.sm, color: colors.onSurface, lineHeight: 20 },
  card: { borderWidth: 2, borderColor: colors.borderStrong, padding: spacing.md, flexDirection: "row", alignItems: "center", gap: spacing.md, backgroundColor: colors.surface },
  iconBox: { width: 44, height: 44, borderWidth: 2, borderColor: colors.borderStrong, alignItems: "center", justifyContent: "center", backgroundColor: colors.surfaceSecondary },
  name: { fontFamily: fonts.display, fontWeight: "900", fontSize: fontSize.base, color: colors.onSurface, letterSpacing: -0.2 },
  desc: { fontFamily: fonts.mono, fontSize: fontSize.xs, color: colors.info, marginTop: 2 },
  badge: { paddingHorizontal: spacing.sm, paddingVertical: 4, backgroundColor: colors.warning, borderWidth: 2, borderColor: colors.borderStrong },
  badgeText: { fontFamily: fonts.mono, fontSize: fontSize.xs, color: colors.onSurface, fontWeight: "700", letterSpacing: 0.5 },
});
