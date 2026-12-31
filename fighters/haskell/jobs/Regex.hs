module Regex (regex) where

import Data.Text (Text)
import Data.Text qualified as T
import Kit
import Text.Regex.TDFA

piece :: Dice Text
piece = do
  kind <- bits 2
  name <- word
  number <- if even kind then T.show . (`mod` 256) <$> bits 12 else pure ""
  if kind == 3 then pure name else do
    host <- word
    end <- if kind == 2 then pure "xyz" else (["com", "org", "net"] !!) . fromIntegral . (`mod` 3) <$> roll
    pure (name <> number <> "@" <> host <> "." <> end)

regex :: Word32 -> Int -> Word32
regex seed n = chain [start + size :: Int | (start, size) <- getAllMatches (letter =~ address)]
  where
    letter = T.unwords (evalState (replicateM n piece) seed)
    address = "[a-z]+[0-9]+@[a-z]+\\.(com|org|net)" :: Text
