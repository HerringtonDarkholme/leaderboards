module Lru (lru) where

import Data.Cache.LRU (LRU, insert, lookup, newLRU)
import Data.List (mapAccumL)
import Kit
import Prelude hiding (lookup)

visit :: Word32 -> LRU Word32 Word32 -> Word32 -> (LRU Word32 Word32, Word32)
visit room cache x = case lookup key cache of
  (used, Just value) -> (used, value)
  (same, Nothing) -> (insert key x same, 1)
  where
    key = x .>>. 8 `mod` (room * 2)

lru :: Word32 -> Int -> Int -> Word32
lru seed room steps = chain (snd (mapAccumL (visit (fromIntegral room)) (newLRU (Just (fromIntegral room))) rolls))
  where
    rolls = evalState (replicateM steps roll) seed
