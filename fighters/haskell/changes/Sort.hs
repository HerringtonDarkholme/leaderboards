module Sort (sort) where

import Data.List (sortBy)
import Data.Ord (comparing)
import Data.Traversable (for)
import Kit

data Record = Record {key :: !Int, id :: !Int}

sort :: Word32 -> Int -> Word32
sort seed n = chain [r.id .^. r.key | r <- sortBy (comparing (.key) <> flip (comparing (.id))) records]
  where
    records = evalState (for [0 .. n - 1] \i -> (`Record` i) <$> bits 12) seed
