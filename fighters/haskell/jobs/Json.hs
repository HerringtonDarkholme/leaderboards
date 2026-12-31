module Json (json) where

import Data.Aeson (FromJSON, ToJSON, decode, encode)
import Data.Text (Text)
import Data.Text qualified as T
import Data.Traversable (for)
import GHC.Generics (Generic)
import Kit

data Person = Person {id :: Int, name :: Text, score :: Int, good :: Bool, tags :: [Text]}
  deriving stock Generic
  deriving anyclass (FromJSON, ToJSON)

person :: Int -> Dice Person
person i = Person i <$> word <*> bits 20 <*> ((== 1) <$> bits 1) <*> (bits 2 >>= (`replicateM` word))

json :: Word32 -> Int -> Word32
json seed n = maybe 0 (chain . map value) (decode (encode people))
  where
    people = evalState (for [0 .. n - 1] person) seed
    value (p :: Person) = p.id + T.length p.name + length p.tags + if p.good then p.score else 0
