// Always hostel time, even if the admin's laptop is set to another zone.
const TIME_ZONE = 'Asia/Kolkata'

export const formatTime = (iso: string) =>
  new Date(iso).toLocaleString('en-IN', {
    timeZone: TIME_ZONE,
    day: 'numeric',
    month: 'short',
    hour: 'numeric',
    minute: '2-digit',
  })

/** Today in the hostel as YYYY-MM-DD ("en-CA" formats dates that way). */
export const hostelToday = () => new Date().toLocaleDateString('en-CA', { timeZone: TIME_ZONE })
