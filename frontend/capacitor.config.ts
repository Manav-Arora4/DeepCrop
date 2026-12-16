import type { CapacitorConfig } from '@capacitor/cli'

// CAP_LAN=1 builds a test app that may call a plain-http backend on the local network.
// Release builds (hosted https backend) leave it unset.
const lan = !!process.env.CAP_LAN

const config: CapacitorConfig = {
  appId: 'com.deepcrop.app',
  appName: 'DeepCrop',
  webDir: 'dist',
  android: { allowMixedContent: lan },
  ...(lan ? { server: { androidScheme: 'http', cleartext: true } } : {}),
}

export default config
