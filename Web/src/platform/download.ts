/** Hands the user a file to save. Entirely local: a Blob URL, no network. */
export function downloadFile(
  bytes: Uint8Array,
  fileName: string,
  type = 'application/octet-stream',
) {
  const url = URL.createObjectURL(new Blob([bytes as BlobPart], { type }))
  const a = document.createElement('a')
  a.href = url
  a.download = fileName
  document.body.append(a)
  a.click()
  a.remove()
  setTimeout(() => URL.revokeObjectURL(url), 10_000)
}
