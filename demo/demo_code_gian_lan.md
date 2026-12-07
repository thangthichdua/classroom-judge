# Mã nộp thử cho SV B và SV C: kiểm tra cảnh báo sao chép

Bài **Dãy con có tổng lớn nhất** trong **Lab 3: Lập trình**. Cả hai chọn **C++**.

1. Đăng nhập `sv.b@sis.hust.edu.vn` / `matkhau-123`, nộp **mã của SV B**.
2. Đăng nhập `sv.c@sis.hust.edu.vn` / `matkhau-123`, nộp **mã của SV C**.
3. Đăng nhập giảng viên `gv.baocao@hust.edu.vn` / `matkhau-123` → Lab 3 → bài Dãy con có tổng lớn nhất → tab **Cảnh báo sao chép**.

Mã của SV C chép từ SV B rồi đổi hết tên biến, viết lại chú thích, đổi cách xuống dòng và khoảng trắng. Hệ thống bỏ qua những khác biệt này nên vẫn báo giống **100%**. Cả hai bài đều đạt AC, nên chỉ chấm tự động thì không phát hiện được.

## Mã của SV B (bài gốc)

```cpp
#include <iostream>
#include <vector>
using namespace std;

// Thuật toán Kadane: duyệt một lần, giữ tổng tốt nhất kết thúc tại vị trí hiện tại
int main() {
    int n;
    cin >> n;
    vector<long long> a(n);
    for (int i = 0; i < n; i++) cin >> a[i];

    long long best = a[0], current = a[0];
    for (int i = 1; i < n; i++) {
        // nối tiếp đoạn cũ hoặc bắt đầu đoạn mới tại i
        current = max(a[i], current + a[i]);
        best = max(best, current);
    }
    cout << best << "\n";
    return 0;
}
```

## Mã của SV C (chép, đổi tên biến và chú thích)

```cpp
#include <iostream>
#include <vector>
using namespace std;

/* Bai tap: tim doan con co tong lon nhat
   Cach lam: quy hoach dong */
int main()
{
    int soLuong;
    cin >> soLuong;
    vector<long long> day(soLuong);
    for (int k = 0; k < soLuong; k++)
        cin >> day[k];

    long long ketQua = day[0], tongHienTai = day[0];
    for (int k = 1; k < soLuong; k++)
    {
        tongHienTai = max(day[k], tongHienTai + day[k]); // cap nhat tong
        ketQua = max(ketQua, tongHienTai);               // luu ket qua tot nhat
    }
    cout << ketQua << "\n";
    return 0;
}
```

## (Tùy chọn) SV A làm cách khác: không bị cảnh báo

SV A có thể nộp cách duyệt tổng tiền tố dưới đây. Mã khác hẳn nên không xuất hiện trong cảnh báo với B hay C.

```cpp
#include <iostream>
using namespace std;

int main() {
    int n;
    cin >> n;
    long long prefix = 0, lowest = 0, answer = -4000000000000000000LL;
    for (int i = 0; i < n; i++) {
        long long x;
        cin >> x;
        prefix += x;
        if (prefix - lowest > answer) answer = prefix - lowest;
        if (prefix < lowest) lowest = prefix;
    }
    cout << answer << "\n";
}
```
