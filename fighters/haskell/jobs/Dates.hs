module Dates (dates) where

import Data.ByteString.Char8 qualified as B
import Data.Time
import Kit

dates :: Word32 -> Int -> Word32
dates seed n = maybe 0 chain (traverse (check . (`addDays` start) . toInteger . (`mod` 40000)) (evalState (replicateM n roll) seed))
  where
    start = fromGregorian 1970 1 1
    check day = do
      let text = formatTime defaultTimeLocale "%F" day
      same <- parseTimeM False defaultTimeLocale "%F" text
      if same == day then Just (fnv (B.pack (text ++ formatTime defaultTimeLocale " %u" day))) else Nothing
