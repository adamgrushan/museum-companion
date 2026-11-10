# Rijksmuseum narration: before and after

Seven paintings, narrated by the app's own code on a Mac (`research/narration/bin/narration_probe`, Apple's on-device Foundation Model). Every narration starts with the same intro ("The Night Watch, by Rembrandt van Rijn, 1642."), spoken at once; only the written part after it is shown here. Times run from recognition to the first written sentence. An iPhone will be slower; that hasn't been measured yet.

**Before:** the museum's description plus two Wikipedia pages (1.5 s limit), written in one pass with the old instructions.

**After:**
- More sources: the museum's gallery wall text and ownership history; Wikidata facts (what the work depicts, who commissioned it, the artist's teachers); Wikipedia summaries of the people and stories shown; the full artwork and artist articles; and the Dutch Wikipedia article, translated on device when no English one exists. Web requests get up to 5 s.
- New instructions, based on the BCMA's [The Art of Writing for Exhibitions](https://museum.bc.ca/brain/the-art-of-writing-for-exhibitions/): one big idea, reveal rather than describe, point the visitor's eyes, understate, and a strong opening and ending.
- The model plans first (big idea, opening, story, what to look for, ending), then writes from that plan.
- Openings rotate through five styles, so consecutive stops start differently: a surprising fact, a person, a moment in time, a detail to find, or what happened to the work later. A cleanup pass drops sentences that talk about "the sources", rhetorical "What if…?" lines, repeated sentences and leaked plan labels, and removes a leading "Imagine".

Known weak spots in the "after" text (it also varies from run to run):
- It can tie a fact from the artist's life to the painting when no source does (the artist's grief in Piano Practice Interrupted showed up in some runs).
- It invents small interpretations and visual details now and then ("a time when personal identity was shifting", a walker's "limp").
- It sometimes restates its big idea at the end.
- It quotes Dutch inscriptions as written (The Threatened Swan).
- The translated Dutch Wikipedia article sometimes misses the 5 s web budget. In this run that happened for the windmill painting, whose narration is thinner without it.
- The plan step adds about 5 s.

## The Night Watch Militia Company of District II under the Command of Captain Frans Banninck Cocq — Rembrandt van Rijn, 1642

`SK-C-5` · sources: Rijksmuseum catalogue record; Rijksmuseum gallery text; Rijksmuseum description (in Dutch); Rijksmuseum ownership history; Wikipedia: The Night Watch; Wikipedia: Rembrandt (the artist)

**Before** (first written sentence at 5.1 s)

> A young girl carrying a dead chicken on her belt stands at the edge of a group of men stepping out through a gate. This painting shows the militia company of District II in Amsterdam led by Captain Frans Banninck Cocq and his lieutenant Willem van Ruytenburch. The work was made in the year sixteen forty two by Rembrandt van Rijn, a Dutch artist known for his skill in capturing movement and light. The figures are armed with pieges, muskets and halberds, with a drummer holding a large drum on the right. An ensign carries the company’s colours, while a dog barks near the right side. The girl with the chicken is linked to the emblem of the arquebusiers, a tradition tied to drinking horns at gatherings. The painting shows the company moving forward from the Kloveniersdoelen, a place tied to their origins. It became known as The Night Watch even though it is not set at night. This work is one of the most famous paintings from the Dutch Golden Age.

**After** (first written sentence at 12.9 s)

> The painting was made for a hall meant for a banquet, not a night scene, even though it later got a name that suggests darkness. It shows a group of men moving out, led by a captain who tells a lieutenant to start marching, and a young girl carrying a dead chicken around her waist. The girl is tied to the company’s colours, which were carried by Jan Visscher Cornelissen, and the shield in the background lists the names of the people who were there. Look at the girl’s belt—the chicken is part of the symbol tied to the arquebusiers and a type of drinking horn used at group banquets. The painting stayed in a different building for years, trimmed to fit, and later rolled up during war—yet the names on the shield never left the scene. These figures were part of a formal gathering meant to show loyalty and identity. The act of carrying the chicken linked the group to their past traditions. The names on the shield have stayed, even as the painting changed hands and shape.

## The Threatened Swan — Jan Asselijn, c. 1650

`SK-A-4` · sources: Rijksmuseum catalogue record; Rijksmuseum gallery text; Rijksmuseum description (translated from Dutch); Wikipedia: The Threatened Swan; Wikidata facts; Wikipedia: Jan Asselijn (the artist)

**Before** (first written sentence at 2.2 s)

> A mute swan stands tall in a nest, guarding its eggs as a dog approaches. The painting shows a life-size swan by Jan Asselijn around the year sixteen fifty, made with oil on canvas. The swan defends its home against the animal, a scene that later took on a political meaning. At the bottom right, the artist left a monogram with the letter A. Over time, people began to see the swan as a symbol of the grand pensionary Johan de Witt, who was said to protect Holland from its foes. Three words were added to the image: one between the swan’s legs, one above the dog’s head, and one on the egg. The painting was once part of the collection of Jan Gildemeester and was listed as an allegory of the grand pensionary de Witt by the year eighteen hundred. It was bought by an art dealer for one hundred guilders for a gallery in The Hague, making it the first purchase by that institution. The work is now held at the Rijksmuseum in Amsterdam.

**After** (first written sentence at 10.9 s)

> That swan—the one fiercely guarding its nest—was never meant to stand for a political leader, but it became one anyway. The painting shows the swan defending its eggs against a dog, its body tense, its presence clear in the center. Later, people added words: "de viand van de staat" above the dog’s head, "Holland" on one of the eggs—these were not there at first. The dog’s head on the left carries a message that was written on top of the scene. None of this was part of the original vision, even though the painting became linked to a man who died in sixteen seventy-two. The details like the low-hanging clouds and flat-looking eggs were less realistic, but they didn’t change the new story. The inscription about the grand pensionary appeared after the fact, when the painting was already in private hands. The swan still holds its ground, and the real story is buried under later labels.

## Isaac and Rebecca, Known as ‘The Jewish Bride’ — Rembrandt van Rijn, c. 1665 - c. 1669

`SK-C-216` · sources: Rijksmuseum catalogue record; Rijksmuseum gallery text; Rijksmuseum description (in Dutch); Wikipedia: The Jewish Bride; Wikidata facts; Wikipedia: Isaac (shown in the work); Wikipedia: Rembrandt (the artist)

**Before** (first written sentence at 3.2 s)

> A man and a woman stand close together, their hands touching in quiet gesture, standing until their knees in front of a wall. The man places his right hand on the woman’s chest, his left arm resting over her shoulders, while she rests her left hand on his hand, her right hand near her belly. This work was made by Rembrandt van Rijn around the year sixteen sixty five to sixteen sixty nine using oil on canvas. The painting is now part of the permanent collection at the Rijksmuseum in Amsterdam. The identity of the couple is uncertain, though some have suggested they might be Rembrandt’s son Titus and his bride, or a poet and his wife. The name The Jewish Bride came later, when an art collector in Amsterdam thought the scene showed a father giving a necklace to his daughter on her wedding day, but that idea is no longer accepted. The artist initially planned a larger version, but the signature at the lower left shows the final size did not change much. The work is seen as one of the greatest expressions of love uniting spirit and body in painting.

**After** (first written sentence at 13.4 s)

> In sixteen sixty-five to sixteen sixty-nine, Rembrandt painted a quiet scene where a man rests his right hand on a woman’s chest while she places her left hand on his, both standing to the knee in front of a wall. The man’s left arm crosses over her shoulders, and her right hand is near her belly—a gesture that feels intimate but not quite certain. This painting was made during a time when personal identity was shifting, and the lack of context leaves only the central theme: love. The detail of the hands shows a closeness, but nothing about names or roles. The painting stays with us not because it tells a name, but because it holds the weight of a moment no one fully knows.

## Self-portrait — Vincent van Gogh, 1887

`SK-A-3262` · sources: Rijksmuseum catalogue record; Rijksmuseum gallery text; Rijksmuseum description (translated from Dutch); Rijksmuseum ownership history; Wikidata facts; Wikipedia: Vincent van Gogh (the artist)

**Before** (first written sentence at 3.4 s)

> A bust portrait shows a man wearing a brown jacket and a gray hat, painted in oil on canvas. Vincent van Gogh, a Dutch Post-Impressionist painter, created this work in September of eighteen eighty-nine. It may have been his last self-portrait, made shortly before he left Saint-Rémy-de-Provence in southern France. He painted these images because he often lacked the money to pay for models. This painting was one of about thirty-two he made over a decade, and it played an important role in his work as a painter. He took the painting with him to Auvers-sur-Oise, near Paris, where he showed it to Dr. Paul Gachet, who was absolutely fanatical about it. Van Gogh sent the picture to his younger brother, the art dealer Theo, with a letter saying he hoped he would notice his facial expressions had become much calmer. He wrote that his eyes still had the same insecure look as before, at least as he saw it. Art historians are divided about whether this painting or another one without a beard is his final self-portrait.

**After** (first written sentence at 7.9 s)

> Look at the brown jacket on the figure—it shows what he wore when he tried to avoid paying for someone else to pose. He moved to Paris in eighteen eighty-six after hearing from his brother about a new way of painting that used bright colours. He made this painting mostly to avoid having to pay for a model. The work shows him dressed like a man from the city, using bold strokes to hide the cost. The gray hat and the jacket—both part of the disguise he created. The choice to paint himself like a stranger in a city showed how he had to change who he was just to survive.

## Piano Practice Interrupted — Willem Bartel van der Kooi, 1813

`SK-A-1065` · sources: Rijksmuseum catalogue record; Rijksmuseum gallery text; Rijksmuseum description (translated from Dutch); Wikidata facts

**Before** (first written sentence at 1.8 s)

> The piano playing is suddenly disrupted as two boys bother the little sister. She turns around in her chair to look at the boys while the piano is being played. The work was made using oil on canvas by Willem Bartel van der Kooi in the year eighteen hundred thirteen. This scene captures a quiet moment of family tension during a musical practice.

**After** (first written sentence at 10.4 s)

> A quiet room where music should be calm, but instead, something stirs. Two boys interrupt their little sister while she plays the piano, and she turns her head to face them. Look at her chair—it shows she’s not just watching, she’s reacting. The painting doesn’t say if it’s a real moment or made up, but the action is clear. That turn of her body reveals what was happening at the time, without words. That glance holds the quiet shift between play and pressure.

## A Windmill on a Polder Waterway, Known as ‘In the Month of July’ — Paul Joseph Constantin Gabriël, c. 1889

`SK-A-1505` · sources: Rijksmuseum catalogue record; Rijksmuseum gallery text; Rijksmuseum description (translated from Dutch); Wikidata facts; Wikipedia: July (shown in the work); Wikipedia: Paul Gabriël (the artist)

**Before** (first written sentence at 2.0 s)

> A windmill stands beside a stretch of water under the summer sky, its image mirrored in the surface. The artist, Paul Joseph Constantin Gabriël, a painter who was part of the Hague School, captured this scene using oil on canvas. A man walks along the road toward the windmill while a house appears on the left and a poldermoon shines in the distance. This work from around eighteen eighty nine shows a quiet moment on a waterway.

**After** (first written sentence at 10.7 s)

> This painting shows two summer days at the same time, something rare for the time. The artist picked a bright day instead of the usual grey ones his group often painted. He focused on how the sunlight hit the land, not just the mood it created. Look at the grass and the sky—they are painted as real things, not just shadows. That meant the whole view became a record of what was seen, not just imagined. That shift turned the scene into a clear snapshot of what happened.

## Winter Landscape with Ice Skaters — Hendrick Avercamp, c. 1608

`SK-A-1718` · sources: Rijksmuseum catalogue record; Rijksmuseum gallery text; Rijksmuseum description (translated from Dutch); Rijksmuseum ownership history; Wikipedia: Winter Landscape with Skaters; Wikidata facts; Wikipedia: Hendrick Avercamp (the artist)

**Before** (first written sentence at 2.2 s)

> The scene unfolds with people enjoying a day on a frozen river, all part of a village setting filled with movement and quiet effort. The work shows ice skaters, bowlers, and walkers on the ice, with a church standing large to the left and an ice sledge on the right. A dog chews on a dead carcass in the lower left corner, while a boat sails away on a sled behind fishermen trying to free a frozen sailboat in the foreground. Among farm tools and a bird trap, the house’s gable holds three ceramic bird traps. The artist used oil on panel to capture this winter moment, marking one of his earliest works. He was shaped by the cold winter of sixteen hundred seventy to sixteen hundred eighty and became the first Dutch painter to focus on snow scenes. The painting draws clear inspiration from a work by Pieter Bruegel the Elder from sixteen hundred sixty-five, including the wooden bird trap. The artist signed the piece at the lower right, hidden like graffiti on a fisherman’s hut. The Rijksmuseum acquired this piece in eighteen ninety-seven with help from the Vereniging Rembrandt.

**After** (first written sentence at 10.8 s)

> That horse in the left foreground—it’s not just part of the scene, it’s the heart of what this painting shows. The crows and the dog are feeding on its body, a grim reminder of what happened when winter turned deadly. The year sixteen oh seven–08 brought one of the coldest periods of the Little Ice Age, and people were out there doing whatever they had to do. Hundreds of figures are on the ice—skaters, workers, walkers—all moving through a world that felt heavy. The painting doesn’t hide the struggle, even as some people enjoy the day. Look at the dead horse—it’s not just a detail, it’s proof that the winter wasn’t just a season, it was a test. This painting stays with us because it shows what happened when the land froze and the people had to adapt. This scene holds the weight of survival.

