(format t "Muraho!~%")
(let ((total 0))
  (loop for n from 1 to 5
        for square = (* n n)
        do (format t "~a~%" square)
           (incf total square))
  (format t "Sum: ~a~%" total))
