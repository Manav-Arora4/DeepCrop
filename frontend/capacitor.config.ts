import type { CapacitorConfig } from '@capacitor/cli'

const config: CapacitorConfig = {
  appId: 'com.deepcrop.app',
  appName: 'DeepCrop',
  webDir: 'dist',
  android: { allowMixedContent: false },
}

export default config
