module Csv (csv) where

import Data.Csv (Field, HasHeader (HasHeader), decode, encode)
import Data.Foldable (toList)
import Data.HashMap.Strict qualified as Map
import Data.Text (Text)
import Data.Text qualified as T
import Kit

cities :: [Text]
cities = ["cairo", "lima", "oslo", "tokyo"]

row :: Dice (Text, Text, Text)
row = do
  city <- (cities !!) <$> bits 2
  quoted <- bits 1
  note <- word
  more <- if quoted == 1 then (\w -> ", \"" <> w <> "\"") <$> word else pure ""
  amount <- T.show <$> bits 12
  missing <- bits 3
  pure (city, note <> more, if missing == 0 then "n/a" else amount)

csv :: Word32 -> Int -> Word32
csv seed n = either error (sums . toList) (decode HasHeader table)
  where
    table = encode (("city", "note", "amount") : evalState (replicateM n row) seed)
    sums :: [(Text, Text, Either Field Int)] -> Word32
    sums rows = chain ([Map.findWithDefault 0 city totals | city <- cities] ++ bad)
      where
        bad = [number | (number, (_, _, Left _)) <- zip [1 ..] rows]
        totals = Map.fromListWith (+) [(city, amount + T.length note) | (city, note, Right amount) <- rows]
