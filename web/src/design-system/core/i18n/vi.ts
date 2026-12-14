export const viMessages = {
  pagination: {
    label: 'Phân trang',
    previous: 'Trang trước',
    next: 'Trang sau',
    page: (n: number) => `Trang ${n}`,
  },
  combobox: {
    placeholder: 'Chọn một mục',
    searchPlaceholder: 'Tìm kiếm…',
    empty: 'Không tìm thấy kết quả',
  },
  command: {
    label: 'Bảng lệnh',
    title: 'Bảng lệnh',
    description: 'Tìm kiếm và thực thi nhanh lệnh bằng bàn phím.',
    listLabel: 'Danh sách lệnh',
  },
  dialog: {
    close: 'Đóng',
  },
  sheet: {
    close: 'Đóng',
  },
  toast: {
    region: 'Thông báo',
    close: 'Đóng thông báo',
  },
  appShell: {
    sidebar: 'Thanh bên',
    expandSidebar: 'Mở rộng thanh bên',
    collapseSidebar: 'Thu gọn thanh bên',
    mainNav: 'Điều hướng chính',
    openNav: 'Mở menu điều hướng',
    navTitle: 'Điều hướng',
    navDescription: (brand: string) => `Chuyển giữa các phân hệ chính của ${brand}.`,
    breadcrumb: 'Đường dẫn',
    search: 'Tìm kiếm hoặc chạy lệnh',
    account: 'Tài khoản',
    profile: 'Hồ sơ',
    signOut: 'Đăng xuất',
    commandTitle: 'Bảng lệnh',
    commandDescription: 'Tìm kiếm trang hoặc thực thi nhanh thao tác bằng bàn phím.',
    commandPlaceholder: 'Nhập lệnh hoặc tìm kiếm…',
    commandEmpty: 'Không tìm thấy lệnh phù hợp.',
  },
};

export type Messages = typeof viMessages;
