"use client";

import { Toggle } from "@/components/ui/primitives";
import { SettingRow, SettingsBody, SettingsCard, SettingsHead } from "@/components/ui/settings";
import { useNotificationSound } from "@/hooks/use-notification-sound";

export function PersonalAlertsCard() {
  const { enabled, setEnabled } = useNotificationSound();

  return <SettingsCard>
    <SettingsHead title="Your alerts" desc="Your preferences on this browser." />
    <SettingsBody>
      <SettingRow title="Notification sound" desc="Play a short sound when a live alert arrives. Your browser may require an initial click.">
        <Toggle on={enabled} onClick={() => setEnabled(!enabled)} />
      </SettingRow>
    </SettingsBody>
  </SettingsCard>;
}
