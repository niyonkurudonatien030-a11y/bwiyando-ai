program squares
  implicit none
  integer :: n, total
  total = 0
  print '(a)', 'Muraho!'
  do n = 1, 5
    print '(i0)', n * n
    total = total + n * n
  end do
  print '(a, i0)', 'Sum: ', total
end program squares
