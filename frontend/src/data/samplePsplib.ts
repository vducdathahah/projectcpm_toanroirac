/** Ví dụ nhỏ tự soạn theo định dạng .sm (8 việc, 2 tài nguyên), không thuộc bộ dữ liệu PSPLIB chính thức. */
export const SAMPLE_SM = `************************************************************************
file with basedata            : vi_du_tu_soan
************************************************************************
projects                      :  1
jobs (incl. supersource/sink ):  8
horizon                       :  20
RESOURCES
  - renewable                 :  2   R
  - nonrenewable              :  0   N
  - doubly constrained        :  0   D
************************************************************************
PRECEDENCE RELATIONS:
jobnr.    #modes  #successors   successors
   1        1          3           2   3   4
   2        1          1           5
   3        1          2           5   6
   4        1          1           7
   5        1          1           8
   6        1          1           8
   7        1          1           8
   8        1          0
************************************************************************
REQUESTS/DURATIONS:
jobnr. mode duration  R 1  R 2
------------------------------------------------------------------------
  1      1     0       0    0
  2      1     3       2    1
  3      1     4       3    0
  4      1     2       2    2
  5      1     5       2    1
  6      1     3       3    2
  7      1     3       1    2
  8      1     0       0    0
************************************************************************
RESOURCEAVAILABILITIES:
  R 1  R 2
    5    3
************************************************************************
`;
