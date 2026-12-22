const vnd = new Intl.NumberFormat('vi-VN')

export const formatVnd = (amount: number) => `${vnd.format(amount)}đ`

export const STATUS_LABEL: Record<string, string> = {
  pending: 'Chờ xử lý',
  paid: 'Đã thanh toán',
  shipped: 'Đã giao',
  cancelled: 'Đã huỷ',
}
