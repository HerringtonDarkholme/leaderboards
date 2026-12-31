module Trees (trees) where

import Kit

data Tree = Leaf !Word32 | Node !Tree !Word32 !Tree

grow :: Int -> Word32 -> Tree
grow 0 x = Leaf x
grow depth x = Node (grow (depth - 1) y) x (grow (depth - 1) (y + 1))
  where
    y = x * 1664525 + 1013904223

total :: Tree -> Word32
total (Leaf x) = x
total (Node left x right) = (total left * 31 .^. total right) + x

trees :: Word32 -> Int -> Int -> Word32
trees seed depth rounds = foldl' step 0 [0 .. rounds - 1] .^. total kept
  where
    !kept = grow depth seed
    step sum' r = sum' * 33 + total (grow depth (seed + fromIntegral r))
