# Mã nộp thử cho SV A: đủ 6 kết quả chấm

Đăng nhập `sv.a@sis.hust.edu.vn` / `matkhau-123` → lớp **Kỹ thuật lập trình - lớp báo cáo** → **Lab 3: Lập trình** → bài **Đếm số nguyên tố**.

Đề: cho `n` (1 ≤ n ≤ 10^6), in số lượng số nguyên tố không vượt quá `n`. Giới hạn 1 giây, 64 MB, 5 test.

Chọn ngôn ngữ **C++** (riêng mục 7 chọn **Python 3**), dán từng đoạn rồi bấm Nộp. Hệ thống giới hạn khoảng 30 giây giữa hai lần nộp, nút Nộp tự đếm ngược.

| # | Kết quả mong đợi | Lỗi cố ý |
|---|---|---|
| 1 | CE: Lỗi biên dịch | Thiếu dấu `;` |
| 2 | WA: Sai kết quả | Coi 1 là số nguyên tố |
| 3 | TLE: Quá thời gian | Thử chia đến `i - 1`, chậm với n = 10^6 |
| 4 | MLE: Quá bộ nhớ | Cấp phát mảng 800 MB |
| 5 | RTE: Lỗi khi chạy | Truy cập ngoài mảng bằng `.at()` |
| 6 | AC: Chính xác | Sàng Eratosthenes |
| 7 | AC (Python) | Sàng Eratosthenes |

## 1. CE: Lỗi biên dịch

```cpp
#include <iostream>
using namespace std;

int main() {
    int n;
    cin >> n
    cout << 0 << "\n";
}
```

## 2. WA: Sai kết quả

```cpp
#include <iostream>
#include <vector>
using namespace std;

int main() {
    int n;
    cin >> n;
    vector<bool> composite(n + 1, false);
    int count = 0;
    for (int i = 1; i <= n; i++) {  // sai: bắt đầu từ 1 nên đếm cả số 1
        if (composite[i]) continue;
        count++;
        if (i > 1)
            for (long long j = 1LL * i * i; j <= n; j += i) composite[j] = true;
    }
    cout << count << "\n";
}
```

## 3. TLE: Quá thời gian

```cpp
#include <iostream>
using namespace std;

int main() {
    int n;
    cin >> n;
    int count = 0;
    for (int i = 2; i <= n; i++) {
        bool prime = true;
        for (int d = 2; d < i; d++)  // chậm: thử chia tới i - 1
            if (i % d == 0) prime = false;
        if (prime) count++;
    }
    cout << count << "\n";
}
```

## 4. MLE: Quá bộ nhớ

```cpp
#include <iostream>
#include <vector>
using namespace std;

int main() {
    int n;
    cin >> n;
    vector<long long> table(100000000, 1);  // 800 MB, giới hạn chỉ 64 MB
    int count = 0;
    for (int i = 2; i <= n; i++) {
        if (table[i] == 0) continue;
        count++;
        for (long long j = 1LL * i * i; j <= n; j += i) table[j] = 0;
    }
    cout << count << "\n";
}
```

## 5. RTE: Lỗi khi chạy

```cpp
#include <iostream>
#include <vector>
using namespace std;

int main() {
    int n;
    cin >> n;
    vector<bool> composite(n, false);  // sai: thiếu phần tử n
    int count = 0;
    for (int i = 2; i <= n; i++) {
        if (composite.at(i)) continue;  // i = n vượt mảng -> chương trình dừng
        count++;
        for (long long j = 1LL * i * i; j < n; j += i) composite[j] = true;
    }
    cout << count << "\n";
}
```

## 6. AC: Chính xác (C++)

```cpp
#include <iostream>
#include <vector>
using namespace std;

int main() {
    int n;
    cin >> n;
    vector<bool> composite(n + 1, false);
    int count = 0;
    for (int i = 2; i <= n; i++) {
        if (composite[i]) continue;
        count++;
        for (long long j = 1LL * i * i; j <= n; j += i) composite[j] = true;
    }
    cout << count << "\n";
}
```

## 7. AC: Chính xác (Python 3)

```python
n = int(input())
composite = bytearray(n + 1)
count = 0
for i in range(2, n + 1):
    if composite[i]:
        continue
    count += 1
    composite[i * i :: i] = b"\x01" * len(range(i * i, n + 1, i))
print(count)
```
