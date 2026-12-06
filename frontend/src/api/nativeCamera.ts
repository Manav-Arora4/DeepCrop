import { Capacitor } from '@capacitor/core'
import { Camera, CameraResultType, CameraSource } from '@capacitor/camera'

export const isNative = () => Capacitor.isNativePlatform()

/** Take a photo (or pick one from the gallery) with the native camera and return it as a JPEG File. */
export async function pickNativePhoto(source: 'camera' | 'gallery'): Promise<File | undefined> {
  try {
    const photo = await Camera.getPhoto({
      source: source === 'camera' ? CameraSource.Camera : CameraSource.Photos,
      resultType: CameraResultType.Uri,
      quality: 85,
      width: 1600,      // keeps uploads well under the backend's 10 MB limit
      correctOrientation: true,
    })
    if (!photo.webPath) return undefined
    const blob = await (await fetch(photo.webPath)).blob()
    return new File([blob], `leaf.${photo.format || 'jpg'}`, { type: blob.type || 'image/jpeg' })
  } catch {
    return undefined // user cancelled
  }
}
