main :: IO ()
main = do
  putStrLn "Muraho!"
  let squares = [n * n | n <- [1 .. 5]] :: [Int]
  mapM_ print squares
  putStrLn ("Sum: " ++ show (sum squares))
