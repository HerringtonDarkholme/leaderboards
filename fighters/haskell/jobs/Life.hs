module Life (life) where

import Data.Vector.Unboxed (Vector)
import Data.Vector.Unboxed qualified as V
import Kit

type Row = Vector Int

-- | The next state of a row, from the rows above and below it.
next :: Row -> Row -> Row -> Row
next above row below = V.zipWith4 rule left sums right row
  where
    sums = V.zipWith3 (\a b c -> a + b + c) above row below
    left = V.cons (V.last sums) (V.init sums)
    right = V.snoc (V.tail sums) (V.head sums)
    rule a b c alive
      | near == 3 || near == 2 && alive == 1 = 1
      | otherwise = 0
      where
        near = a + b + c - alive

step :: [Row] -> [Row]
step grid = zipWith3 next (last grid : grid) grid (drop 1 grid ++ take 1 grid)

life :: Word32 -> Int -> Int -> Word32
life seed size rounds = chain (concatMap V.toList (iterate step grid !! rounds))
  where
    cell = fromEnum . (== 0) <$> bits 2
    grid = evalState (replicateM size (V.fromList <$> replicateM size cell)) seed
