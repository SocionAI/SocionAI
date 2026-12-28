import React, { useState } from "react";
import { Modal, Pressable, StyleSheet, Text, TextInput, View } from "react-native";

export interface MobileCallDisposition {
  number: string;
  result: string;
  notes: string;
}

const styles = StyleSheet.create({
  card: { backgroundColor: "#4F46E5", borderRadius: 16, padding: 16 },
  eyebrow: { fontSize: 11, fontWeight: "700", color: "#E0E7FF", textTransform: "uppercase" },
  heading: { marginTop: 4, fontSize: 18, fontWeight: "700", color: "#FFFFFF" },
  row: { marginTop: 12, flexDirection: "row", gap: 8 },
  input: { flex: 1, borderRadius: 8, backgroundColor: "#FFFFFF", paddingHorizontal: 12, paddingVertical: 8, color: "#0F172A" },
  dialBtn: { borderRadius: 8, backgroundColor: "#10B981", paddingHorizontal: 16, paddingVertical: 8, justifyContent: "center" },
  dialBtnText: { fontWeight: "700", color: "#FFFFFF" },
  backdrop: { flex: 1, justifyContent: "flex-end", backgroundColor: "rgba(0,0,0,0.5)", padding: 16 },
  sheet: { borderRadius: 16, backgroundColor: "#FFFFFF", padding: 16, gap: 12 },
  sheetTitle: { fontSize: 16, fontWeight: "700", color: "#0F172A" },
  sheetInput: { borderRadius: 8, borderWidth: 1, borderColor: "#CBD5E1", paddingHorizontal: 12, paddingVertical: 8, color: "#0F172A" },
  cancelBtn: { flex: 1, borderRadius: 8, borderWidth: 1, borderColor: "#CBD5E1", paddingVertical: 10, alignItems: "center" },
  submitBtn: { flex: 1, borderRadius: 8, backgroundColor: "#4F46E5", paddingVertical: 10, alignItems: "center" },
});

export function SocionMobileTelephonyCard({
  onSubmitDisposition,
}: {
  onSubmitDisposition?: (payload: MobileCallDisposition) => void;
}): React.ReactElement {
  const [dialNumber, setDialNumber] = useState("+91");
  const [modalOpen, setModalOpen] = useState(false);
  const [result, setResult] = useState("Ring No Answer / Not Picked");
  const [notes, setNotes] = useState("");

  return (
    <View style={styles.card}>
      <Text style={styles.eyebrow}>SocionAI Mobile Dialer &amp; KPIs</Text>
      <Text style={styles.heading}>One-Tap Dial &amp; ACW</Text>
      <View style={styles.row}>
        <TextInput value={dialNumber} onChangeText={setDialNumber} placeholder="+91 98..." style={styles.input} />
        <Pressable onPress={() => setModalOpen(true)} style={styles.dialBtn}>
          <Text style={styles.dialBtnText}>Dial</Text>
        </Pressable>
      </View>

      <Modal visible={modalOpen} transparent animationType="slide">
        <View style={styles.backdrop}>
          <View style={styles.sheet}>
            <Text style={styles.sheetTitle}>Call Disposition ({dialNumber})</Text>
            <TextInput value={result} onChangeText={setResult} style={styles.sheetInput} />
            <TextInput value={notes} onChangeText={setNotes} placeholder="Disposition notes..." style={styles.sheetInput} />
            <View style={styles.row}>
              <Pressable onPress={() => setModalOpen(false)} style={styles.cancelBtn}>
                <Text>Cancel</Text>
              </Pressable>
              <Pressable
                onPress={() => {
                  onSubmitDisposition?.({ number: dialNumber, result, notes });
                  setModalOpen(false);
                }}
                style={styles.submitBtn}
              >
                <Text style={styles.dialBtnText}>Submit</Text>
              </Pressable>
            </View>
          </View>
        </View>
      </Modal>
    </View>
  );
}
