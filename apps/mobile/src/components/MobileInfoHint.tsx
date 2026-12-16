import React, { useState } from "react";
import { Modal, Pressable, Text, View } from "react-native";

export interface MobileCardHintSpec {
  what: string;
  when: string;
  why: string;
  formula?: string;
}

export interface MobileInfoHintProps {
  title: string;
  hint: MobileCardHintSpec;
  testID?: string;
}

export function MobileInfoHint({
  title,
  hint,
  testID = "mobile-info-hint",
}: MobileInfoHintProps): React.ReactElement {
  const [open, setOpen] = useState(false);

  return (
    <>
      <Pressable
        testID={testID}
        accessibilityRole="button"
        accessibilityLabel={`About ${title}`}
        onPress={() => setOpen(true)}
        className="h-7 w-7 items-center justify-center rounded-full border border-[#100D08]/20 bg-[#FAF8F5]"
      >
        <Text className="text-xs font-extrabold text-[#100D08]">?</Text>
      </Pressable>

      <Modal
        visible={open}
        transparent
        animationType="fade"
        onRequestClose={() => setOpen(false)}
      >
        <View className="flex-1 items-center justify-center bg-black/50 px-5">
          <View className="w-full max-w-md rounded-2xl border border-[#E5DDD2] bg-white p-5">
            <View className="flex-row items-center justify-between border-b border-[#E5DDD2] pb-3">
              <Text className="text-sm font-extrabold uppercase tracking-wide text-[#100D08]">
                {title}
              </Text>
              <Pressable
                accessibilityRole="button"
                accessibilityLabel={`Close ${title} details`}
                onPress={() => setOpen(false)}
                className="rounded-md px-2 py-1"
              >
                <Text className="text-base font-bold text-[#94122C]">×</Text>
              </Pressable>
            </View>

            <View className="mt-3 gap-3">
              <View>
                <Text className="text-xs font-bold text-[#94122C]">What</Text>
                <Text className="text-xs text-[#100D08]/85">{hint.what}</Text>
              </View>
              <View>
                <Text className="text-xs font-bold text-[#94122C]">When</Text>
                <Text className="text-xs text-[#100D08]/85">{hint.when}</Text>
              </View>
              <View>
                <Text className="text-xs font-bold text-[#94122C]">Why</Text>
                <Text className="text-xs text-[#100D08]/85">{hint.why}</Text>
              </View>
              {hint.formula ? (
                <View>
                  <Text className="text-xs font-bold text-[#94122C]">
                    Calculation / Formula
                  </Text>
                  <View className="mt-1 rounded-md border border-[#E5DDD2] bg-[#FAF8F5] px-2.5 py-2">
                    <Text className="font-mono text-[11px] text-[#100D08]">
                      {hint.formula}
                    </Text>
                  </View>
                </View>
              ) : null}
            </View>
          </View>
        </View>
      </Modal>
    </>
  );
}
