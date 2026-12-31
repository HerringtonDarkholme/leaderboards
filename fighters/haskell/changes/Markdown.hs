module Markdown (markdown) where

import Data.Function (on)
import Data.List (groupBy)
import Data.Text (Text)
import Data.Text qualified as T
import Data.Text.Encoding (encodeUtf8)
import Kit

phrase :: Dice Text
phrase = do
  more <- bits 3
  T.unwords <$> replicateM (3 + more) (bits 4 >>= dress)
  where
    dress :: Int -> Dice Text
    dress 0 = (\w -> "**" <> w <> "**") <$> word
    dress 1 = (\w -> "`" <> w <> "`") <$> word
    dress 2 = pure "<"
    dress 3 = pure "&"
    dress _ = word

line :: Int -> Dice Text
line 0 = do
  level <- (`mod` 3) <$> bits 2
  (T.replicate (1 + level) "#" <>) . (" " <>) <$> phrase
line 4 = pure ""
line 5 = do
  more <- bits 1
  cells <- replicateM (2 + more) phrase
  pure ("| " <> T.intercalate " | " cells <> " |")
line kind
  | kind < 4 = ("- " <>) <$> phrase
  | otherwise = phrase

tag :: Text -> Text -> Text
tag name text = "<" <> name <> ">" <> text <> "</" <> name <> ">"

inline :: Text -> Text
inline = toggle "**" "b" . toggle "`" "code" . T.replace "<" "&lt;" . T.replace "&" "&amp;"
  where
    toggle mark name = T.concat . zipWith (<>) ("" : cycle ["<" <> name <> ">", "</" <> name <> ">"]) . T.splitOn mark

-- | Lines that belong together.
render :: [Text] -> Text
render block
  | all isItem block = wrap "ul" (tag "li" . inline . T.drop 2)
  | all isRow block = wrap "table" (tag "tr" . foldMap (tag "td" . inline) . T.splitOn " | " . T.drop 2 . T.dropEnd 2)
  | otherwise = foldMap single block
  where
    wrap name item = tag name ("\n" <> foldMap ((<> "\n") . item) block) <> "\n"
    single "" = ""
    single text = case T.span (== '#') text of
      ("", _) -> tag "p" (inline text) <> "\n"
      (marks, title) -> tag ("h" <> T.show (T.length marks)) (inline (T.drop 1 title)) <> "\n"

isItem :: Text -> Bool
isItem = T.isPrefixOf "- "

isRow :: Text -> Bool
isRow = T.isPrefixOf "| "

markdown :: Word32 -> Int -> Word32
markdown seed blocks = fnv (encodeUtf8 (foldMap render (groupBy ((==) `on` \text -> (isItem text, isRow text)) (T.lines page))))
  where
    page = T.unlines (evalState (replicateM blocks (bits 3 >>= line)) seed)
