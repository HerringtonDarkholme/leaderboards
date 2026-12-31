module Matrix (matrix) where

import Data.List (transpose)
import Data.Vector.Unboxed (Vector)
import Data.Vector.Unboxed qualified as V
import Kit

-- Inlined, its loop would be split across the two lists.
{-# NOINLINE dot #-}
dot :: Vector Double -> Vector Double -> Int
dot row column = truncate (V.sum (V.zipWith (*) row column))

matrix :: Word32 -> Int -> Word32
matrix seed n = chain (dot <$> map V.fromList a <*> map V.fromList (transpose b))
  where
    (a, b) = evalState ((,) <$> table <*> table) seed
    table = replicateM n (replicateM n cell)
    cell = (\x -> fromIntegral (x .>>. 8 `mod` 1000)) <$> roll
