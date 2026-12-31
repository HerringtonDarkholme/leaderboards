module Words (wordCount) where

import Data.HashMap.Strict qualified as Map
import Data.List (sortOn)
import Data.Ord (Down (Down))
import Data.Text.Encoding (encodeUtf8)
import Kit

wordCount :: Word32 -> Int -> Word32
wordCount seed n = chain [fnv (encodeUtf8 w) + count | (w, count) <- take 10 (sortOn (\(w, count) -> (Down count, w)) (Map.toList counts))]
  where
    counts = Map.fromListWith (+) [(w, 1) | w <- evalState (replicateM n word) seed]
