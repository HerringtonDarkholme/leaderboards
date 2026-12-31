module Lru (lru) where

import Data.Cache.LRU (LRU, insert, lookup, newLRU)
import Data.List (mapAccumL)
import Kit
import Prelude hiding (lookup)

visit :: Word32 -> LRU Word32 (Word32, Word32) -> (Word32, Word32) -> (LRU Word32 (Word32, Word32), Word32)
visit room cache (now, x) = case lookup key cache of
  (used, Just (value, since)) | now - since < room -> (used, value)
  (same, _) -> (insert key (x, now) same, 1)
  where
    key = x .>>. 8 `mod` (room * 2)

lru :: Word32 -> Int -> Int -> Word32
lru seed room steps = chain (snd (mapAccumL (visit (fromIntegral room)) (newLRU (Just (fromIntegral room))) rolls))
  where
    rolls = zip [0 ..] (evalState (replicateM steps roll) seed)
