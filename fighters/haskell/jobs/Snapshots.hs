module Snapshots (snapshots) where

import Data.List (scanl')
import Data.Vector ((!))
import Data.Vector qualified as V
import Kit

data Tree = Tip | Node !Tree !Int !Tree

-- | A new tree. The old one stays as it was.
insert :: Tree -> Int -> Tree
insert Tip key = Node Tip key Tip
insert tree@(Node left here right) key = case compare key here of
  LT -> Node (insert left key) here right
  EQ -> tree
  GT -> Node left here (insert right key)

-- | The key, or the last one on the way to where it would be.
seek :: Int -> Int -> Tree -> Int
seek key last' (Node left here right) | last' /= key = seek key here (if key < here then left else right)
seek _ last' _ = last'

snapshots :: Word32 -> Int -> Word32
snapshots seed n = chain (evalState play seed)
  where
    play = do
      keys <- replicateM n (bits 20)
      let versions = V.fromListN n (drop 1 (scanl' insert Tip keys))
          pick x = versions ! (fromIntegral x `mod` n)
      replicateM n (flip (`seek` 0) . pick <$> roll <*> bits 20)
