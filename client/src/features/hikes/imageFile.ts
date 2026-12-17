/** Provera slike pre slanja (ista pravila kao engine/app/services/images.py). */
export const MAX_IMAGE_BYTES = 5 * 1024 * 1024

export const IMAGE_ACCEPT = 'image/png,image/jpeg'

/** Poruka o grešci ili null ako je slika u redu. */
export function imageFileError(file: File): string | null {
  if (!['image/png', 'image/jpeg'].includes(file.type)) return 'Dozvoljene su samo JPG i PNG slike.'
  if (file.size > MAX_IMAGE_BYTES) return 'Slika može imati najviše 5 MB.'
  return null
}
